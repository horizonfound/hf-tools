#!/usr/bin/env python3
"""Show a backup's report inside the Claude app (or any browser) at
http://127.0.0.1:<port>/report.html, and let its folder links open Finder (File Explorer on a PC).

A page served from localhost is not allowed to open file:// links itself, so
the page asks this server to do it: GET /open?path=<folder>. Only folders the
report names (the source, their drive, the second copy) or folders inside them
may be opened; anything else is refused. Listens on 127.0.0.1 only, so nothing outside this computer can
reach it. Opened by double-click in Safari, the same links work on their own.

Its log is ~/.studio/logs/report <backup> <tag>.log (log_name), never inside the backup's records.

    python3 serve_report.py "<session folder>" [--port 8765]
"""
import argparse
import hashlib
import html
import json
import re
import subprocess
import threading
import sys
import time
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from finder import open_folder as show_in_finder, open_file as open_in_player
import clips  # noqa: E402  (which files are video)
import studio_file  # noqa: E402  (which drive is a memory card)
import record_file  # noqa: E402  (records saved whole)
import fresh  # noqa: E402  (read at startup: which code this process loaded; see fresh.py)
import look  # noqa: E402  (the pages' own font: GET /look-font)
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
this_computer.utf8_output()


HERE = Path(__file__).resolve().parent


def quiet():
    """How this server runs its helpers (a rename, the report rebuilt): on a PC with no window of their own
    (unproven on a real PC). A server started from a page has no console, and Windows gives every console program
    such a process starts a new, visible black window; closing it by hand would cut a rename off half way.
    CREATE_NO_WINDOW gives the helper a console with no window instead. A Mac: nothing changes."""
    return {"creationflags": 0x08000000} if this_computer.WINDOWS else {}   # CREATE_NO_WINDOW


# a refusal that already tells them what to do next is said as it is; any other stop gets "Tell the Assistant..."
SAYS_WHAT_TO_DO = ("Pick a different name", "Pick another name", "Take it out of your queue first", "Try this again when it's done",
                   "Try again when it's done", "Type a name", "So the file names stay as they are",
                   "unlock it and try again", "Tell the Assistant, and it will look", "Free some space",
                   # T19, T20 (v26 drive safety)
                   "Tell the Assistant, and it will take a look", "Check it, then try again", "Try again in a moment",
                   "changed anything. Tell the Assistant")
JOIN_SHOWN = 180        # seconds "Done. They're in one folder now." stays beside where its button was


HOLD_AGAIN = 240        # seconds: how often the hold is renewed while one rename is at work (fresh.py believes one for ten minutes)


class Renames:
    """What the page asks to have renamed or joined, run one at a time in the background (each is a script that
    touches files on their drive, and they share one lock). Three kinds, each with its own line on the page:
      a shoot's FOLDER    key "<shoot id>"         rename_shoot.py --shoot <id> --name <name>
      a shoot's FILES     key "files:<shoot id>"   rename_shoot.py --shoot <id> --files <name>
      every shoot of the backup into one folder    key "join"   join_shoots.py --all
    Each state is queued, running, done or problem, with a line for the page (never a path)."""
    def __init__(self, session, studio):
        self.session, self.studio = session, studio
        self.state = {}
        self.queue = []
        self.lock = threading.Lock()
        self.worker = None
        self.hold = None
        self.ended = False

    @staticmethod
    def key(kind, shoot_id):
        return {"folder": shoot_id, "files": f"files:{shoot_id}", "join": "join"}[kind]

    def ask(self, shoot_id, name, kind="folder"):
        import first_look
        O = first_look.OUR_V35
        key = self.key(kind, shoot_id)
        with self.lock:
            waiting = "Waiting its turn." if self.queue or self._busy() else {"folder": O["folder_working"], "files": O["files_working"], "join": O["one_working"]}[kind]
            self.state[key] = {"state": "queued", "name": name, "line": waiting}
            self.queue = [q for q in self.queue if q[0] != key] + [(key, kind, shoot_id, name)]
            if self.hold is None:       # N17 (v26 drive safety): an update never starts this server over while a rename waits its turn
                self.hold = fresh.hold("renames")
            if not self.worker or self.ended or not self.worker.is_alive():
                self.ended = False
                self.worker = threading.Thread(target=self._run, daemon=True)
                self.worker.start()

    def _busy(self):
        return any(v["state"] == "running" for v in self.state.values())

    def join_state(self):
        """How "Put them in one folder instead" stands, for the page: its state and line, or {"state": "none"}
        (also once a finished one has been shown for a few minutes)."""
        with self.lock:
            st = dict(self.state.get("join") or {})
        if not st:
            return {"state": "none"}
        if st.get("state") == "done" and time.monotonic() - st.get("ended", time.monotonic()) > JOIN_SHOWN:
            return {"state": "none"}
        return {k: st[k] for k in ("state", "line", "ok") if k in st}

    def _renew(self):
        """With the lock held: a new hold, taken BEFORE the old one is let go, so there is never an instant with none."""
        was, self.hold = self.hold, fresh.hold("renames")
        if was is not None:
            was.release()

    def _keep_holding(self, over):
        """While one rename runs (a big shoot on a slow drive can take longer than a hold is believed), renew it."""
        while not over.wait(HOLD_AGAIN):
            with self.lock:
                if self.hold is None or over.is_set():
                    return
                self._renew()

    def _run(self):
        import first_look
        V, O = first_look.V35, first_look.OUR_V35
        while True:
            with self.lock:
                if not self.queue:
                    if self.hold is not None:
                        self.hold.release()
                        self.hold = None
                    self.ended = True           # said under the lock: an ask that comes now starts a new worker
                    return
                self._renew()                   # N17: (a hold is only believed for ten minutes, so each rename in line renews it)
                key, kind, shoot_id, name = self.queue.pop(0)
                self.state[key] = {"state": "running", "name": name,
                                   "line": {"folder": O["folder_working"], "files": O["files_working"], "join": O["one_working"]}[kind]}
            if kind == "join":
                cmd = [sys.executable, str(HERE / "join_shoots.py"), self.session, "--all"]
            elif kind == "files":
                cmd = [sys.executable, str(HERE / "rename_shoot.py"), self.session, "--shoot", shoot_id, "--files=" + name]      # "=": a name that starts with a dash is a name, never a flag
            else:
                cmd = [sys.executable, str(HERE / "rename_shoot.py"), self.session, "--shoot", shoot_id, "--name=" + name]
            over = threading.Event()
            threading.Thread(target=self._keep_holding, args=(over,), daemon=True).start()
            try:
                r = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", **quiet())
            finally:
                over.set()
            out = (r.stdout + r.stderr).strip().splitlines()
            last = out[-1] if out else ""
            ok = r.returncode == 0
            nothing = any("Nothing to do" in x or "Nothing to join" in x for x in out[-2:])
            if ok and kind == "join":
                still = first_look.join_left(self.studio)     # a joined-away folder with something of theirs in it stays
                st = {"state": "done", "line": first_look.left_words(still, "one_done_left") if still else V["one_done"],
                      "ok": True, "ended": time.monotonic()}
            elif ok and kind == "files":
                n = next((int(m.group(1)) for x in reversed(out) for m in [re.match(r"\s*RENAMED (\d+)\s*$", x)] if m), None)
                if nothing or n is None:
                    st = {"state": "done", "line": O["files_same"]}
                else:
                    st = {"state": "done", "ok": True, "line": V["files_saved_one"] if n == 1 else V["files_saved"].format(n=f"{n:,}")}
            elif ok and nothing:
                st = {"state": "done", "line": O["folder_same"]}
            elif ok:
                st = {"state": "done", "ok": True, "line": V["folder_saved"]}
            else:
                why = next((x.replace("STOP: ", "", 1).strip() for x in reversed(out) if x.strip().startswith("STOP: ")), "")
                tail = " Tell the Assistant and it'll sort it out."
                stand = ""
                if not why and kind != "join":
                    try:    # D12 (v26 drive safety): what stopped it was a file that failed its check at the end of
                        import rename_shoot    # a rename: that is said, never "nothing was lost"
                        stand = rename_shoot.standing_words([x for x in rename_shoot.standing(self.studio) if not x.get("unreadable")])
                    except (Exception, SystemExit):  # noqa: BLE001
                        stand = ""
                if not why and kind == "join":
                    try:    # R3: the same for a join: what its check at the end found is said, never "nothing was lost"
                        import join_shoots
                        n = join_shoots.unproved(self.studio)
                        stand = (O["one_unproved_one"] if n == 1 else O["one_unproved"].format(n=f"{n:,}")) if n else ""
                    except (Exception, SystemExit):  # noqa: BLE001
                        stand = ""
                if stand:
                    why, tail = stand, ""
                elif not why or "/" in why or "\\" in why:   # no file paths on the page (a PC's use backslashes)
                    why = "Something stopped it, and nothing was lost."
                elif any(x in why for x in SAYS_WHAT_TO_DO):
                    tail = ""          # the script's own plain words already say what to do (a name that is taken, a backup still running)
                st = {"state": "problem", "line": why + tail}
            st["name"] = name
            with self.lock:
                self.state[key] = st
            try:  # the report shows the new name and folder
                rebuild_report(self.session)
            except Exception as ex:
                sys.stderr.write(f"report not rebuilt: {ex}\n")


def rebuild_report(session):
    """Write the report again, in a fresh process. This server can run for days, and a page built with the
    code it loaded at start comes out in yesterday's look after the Assistant has been updated (Dustin, Nov 5:
    "Use these" on Show me more rebuilt the report and a change made minutes earlier was gone from it). A
    fresh process always uses the code on disk."""
    r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "report_page.py"), str(session)],
                       capture_output=True, encoding="utf-8", errors="replace", **quiet())
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[-300:])


_HURT_BUILT = {}        # a backup's records -> the settle's log its report was last built again for


def built_unread(studio):
    """Does the report on disk (or the shoot's page over it, for one of several cards) say that one of the backup's own notes
    could not be read (settle.keep_card, "unread")?"""
    import settle
    for name in ("report.html", "report-card.html", "shoot-report.html"):
        try:
            text = (Path(studio) / name).read_text(encoding="utf-8")
        except (OSError, ValueError):
            continue
        if any(html.escape(settle.OUR_WORDS[k]) in text for k in ("unread", "unread_folder")):
            return True
    return False


def say_what_was_found(studio):
    """T24 (v26 drive safety). When copies on the drive were found changed or missing after the report was written (while the
    shoots were put away, by a rename or a join from the chat, by a look at the card put in again), the report on disk
    still says "safe to format": it is built again before it is handed over, once for each time one of those records
    is newer than it. Nothing on any other backup (a few small looks)."""
    try:
        studio = Path(studio)
        if built_unread(studio):        # written while a record could not be read: again as soon as that can be told
            import settle
            if not settle.keep_card(studio)["unread"]:
                rebuild_report(studio)
            return
        newest = []
        for name in ("settle-log.json", "settled.json", "rename-log.json", "join-log.json", "clip-rotations.json", "damage-found.json"):
            try:
                newest.append((studio / name).stat().st_mtime_ns)
            except OSError:
                continue
        if not newest:
            return
        now = max(newest)
        page = studio / "report.html"
        if _HURT_BUILT.get(str(studio)) == now or not page.exists() or page.stat().st_mtime_ns > now:
            return
        import report_page
        if report_page.damage_line(studio):
            rebuild_report(studio)
        _HURT_BUILT[str(studio)] = now
    except Exception as ex:  # noqa: BLE001  (the report is still shown; the reason goes to the log)
        sys.stderr.write(f"report not built again: {ex.__class__.__name__}: {ex}\n")


def log_name(studio):
    """The name of the log for one backup's report server: "report <the backup's name> <a short tag>". Kept in
    ~/.studio/logs (fresh.server_log), not in the backup's records, which the settle step moves: on a PC a log a
    running server holds open would stop that move. The tag tells two backups with the same name apart."""
    studio = Path(studio)
    night = studio.parent.name if studio.name == "_studio" else studio.name
    try:
        whole = studio.resolve()
    except OSError:
        whole = studio
    from where import place_key
    tag = hashlib.sha1(place_key(whole).encode("utf-8", "replace")).hexdigest()[:8]
    return f"report {night[:60]} {tag}"


def report_url(studio):
    """The live report's address for one backup, starting its little server if none answers for it. Used by the
    home page's "See the report" (Dustin, Nov 5: once he pressed Back to home there was no way back to the
    report). A port can be taken over by another backup's server later, so "alive" is not enough: the server
    has to say it serves this backup (/which). Asked never through a proxy (this_computer.open_local): a proxy
    can't see this computer's own pages, so the server would always look gone and another one be started."""
    studio = Path(studio)
    f = studio / "report-url.txt"
    if this_computer.no_windows():      # inside a test: no page server is started
        return None

    def serving(url):
        try:
            d = json.loads(this_computer.open_local(url.rsplit("/", 1)[0] + "/which", timeout=1).read())
            return Path(d.get("studio", "")).resolve() == studio.resolve()
        except Exception:  # noqa: BLE001
            return False

    if f.exists():
        old = f.read_text(encoding="utf-8").strip()
        if old and serving(old):
            return old
    if not (studio / "report.html").exists():
        return None
    try:
        fresh.start_server([sys.executable, str(Path(__file__).resolve()), str(studio)], log_name(studio))
    except OSError:
        return None
    for _ in range(60):
        time.sleep(0.1)
        if f.exists():
            url = f.read_text(encoding="utf-8").strip()
            if url and serving(url):
                return url
    return None


def queue_url():
    """The live queue page's address. If no queue server answers, start one (edit_queue.py serve) and wait for its line.
    "Is it up?" is asked never through a proxy (this_computer.open_local), as in report_url."""
    if this_computer.no_windows():      # inside a test: no page server is started
        return None
    try:
        import edit_queue
        f = edit_queue.HOME / "queue-url.txt"
        if f.exists():
            old = f.read_text(encoding="utf-8").strip()
            try:
                this_computer.open_local(old, timeout=1).read(1)
                return old
            except Exception:  # noqa: BLE001
                pass
        fresh.start_server([sys.executable, str(Path(__file__).resolve().parent / "edit_queue.py"), "serve"], "queue")
        for _ in range(40):
            time.sleep(0.1)
            if f.exists():
                url = f.read_text(encoding="utf-8").strip()
                try:
                    this_computer.open_local(url, timeout=1).read(1)
                    return url
                except Exception:  # noqa: BLE001
                    continue
    except Exception:  # noqa: BLE001
        pass
    return None


class Picks:
    """"Use these six" from the report, run in the background: record the picks as the photographer's,
    mark them in Lightroom (and set aside the keyword of any dropped pick), make the previews, rebuild
    the report. One at a time; the page polls /picks-status."""
    def __init__(self, session, studio):
        self.session, self.studio = session, studio
        self.state = {}
        self.queue = []
        self.lock = threading.Lock()
        self.worker = None

    def ask(self, shoot_id, nums):
        with self.lock:
            self.state[shoot_id] = {"state": "queued", "line": "Saving your picks..."}
            self.queue = [q for q in self.queue if q[0] != shoot_id] + [(shoot_id, nums)]
            if not self.worker or not self.worker.is_alive():
                self.worker = threading.Thread(target=self._run, daemon=True)
                self.worker.start()

    def _run(self):
        while True:
            with self.lock:
                if not self.queue:
                    return
                shoot_id, nums = self.queue.pop(0)
                self.state[shoot_id] = {"state": "running", "line": "Saving your picks..."}
            spec = f"{shoot_id}=" + ",".join(str(n) for n in nums)
            r = subprocess.run([sys.executable, str(HERE / "peek_sheets.py"), "pick", self.session, spec, "--by", "photographer"],
                               capture_output=True, encoding="utf-8", errors="replace", **quiet())
            ok = r.returncode == 0
            if ok:
                r2 = subprocess.run([sys.executable, str(HERE / "sneak_peeks.py"), "--night", self.session], capture_output=True,
                                    encoding="utf-8", errors="replace", **quiet())
                ok = r2.returncode in (0, 2)
                subprocess.run([sys.executable, str(HERE / "first_look.py"), self.session], capture_output=True, encoding="utf-8",
                               errors="replace", **quiet())
            with self.lock:
                self.state[shoot_id] = ({"state": "done", "line": "Done. These are your first-look photos now."} if ok
                                        else {"state": "problem", "line": "Something stopped it, and nothing was changed. Tell the Assistant and it'll sort it out."})
            try:
                rebuild_report(self.session)
            except Exception as ex:
                sys.stderr.write(f"report not rebuilt: {ex}\n")


def arrange_words():
    import arrange
    return arrange.NOT_UNDERSTOOD


def named_as_text(want, folders):
    """A PC: is `want`, read the way Windows reads a name (either slash, any capitals, "." and ".." worked out), one
    of `folders` or inside one? Text only: nothing is looked up, so no other computer is asked anything. Windows can't
    climb above \\\\computer\\share with "..", so a match also pins the computer and the share to one of the report's
    own (unproven on a real PC). A folder whose name has no drive letter, or no computer and share, never matches."""
    import ntpath   # how Windows reads a name, on any computer (only ever asked on a PC)

    def whole(drive):   # "E:", or "\\computer\share" with both named (not "\\", "\\?\...", "\\.\...")
        if len(drive) == 2 and drive[1] == ":" and drive[0].isalpha():
            return True
        bits = drive[2:].split("\\") if drive.startswith("\\\\") else []
        return len(bits) == 2 and all(bits) and bits[0] not in ("?", ".")

    try:   # Windows' own normpath (Python 3.12 and later) refuses a name with a stray NUL in it: not a folder of ours
        w = ntpath.normcase(ntpath.normpath(want)).rstrip("\\")
        for a in folders:
            f = ntpath.normcase(ntpath.normpath(str(a))).rstrip("\\")
            if not whole(ntpath.splitdrive(f)[0]):
                continue
            if w == f or w.startswith(f + "\\"):
                return True
    except (TypeError, ValueError):
        pass
    return False


def on_a_card(folder, studio):
    """N4 (v26 drive safety): is this folder on a memory card? A window on one makes the computer write its own notes
    there (.DS_Store), and no button of the report asks for it. The card is in the list of folders this server knows
    only because the backup's records name where the photos came from. Asked afresh at each press: a card comes
    and goes. The drive that holds this backup's own records is never taken for one, so the backup's folder opens
    whether or not it was sorted (an unsorted one holds the card's own DCIM folder)."""
    try:
        top = studio_file.is_card(folder)
        return top is not None and not Path(studio).resolve().is_relative_to(Path(top).resolve())
    except (OSError, ValueError):
        return False


CARD_PATH = re.compile(r"^/card/(\d+)(/.*)?$")
POST_CAP = 65536        # the most a page may send in one POST (every one is a few short fields)
NAMING_SHOWN = 180      # seconds the "renamed to match" line stays beside its button after the last rename


def context_for(session, studio):
    """What one backup's requests need: its records, the folders its buttons may open, its two workers."""
    studio = Path(studio)
    manifest = json.loads((studio / "manifest.json").read_text(encoding="utf-8"))
    return {"studio": str(studio), "directory": str(studio),
            "allowed": tuple(p for p in (manifest.get("source"), manifest.get("dest"), manifest.get("second")) if p),
            "renames": Renames(str(session), studio), "picks": Picks(str(session), studio), "naming": None}


def shoot_stamp(studio):
    """When this backup's link to a shoot of several cards (shoot.json) last changed; None when it has none."""
    try:
        st = (Path(studio) / "shoot.json").stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def read_cards(root, known=None):
    """One card of a shoot on several cards (shoot_report.py): every card's records are served too, at /card/N/.
    Returns (cards, is a shoot). A card this server already serves keeps its workers (a rename under way is not
    forgotten); the backup the server was started for is always its own root."""
    import shoot_report
    known = known or {}
    cards = {}
    data = shoot_report.read(Path(root["studio"]))
    for c in (data or {}).get("cards", []):
        if not c.get("found"):
            continue
        rec = Path(c["found"])
        if rec.resolve() == Path(root["studio"]).resolve():
            cards[int(c["card"])] = root
            continue
        had = next((k for k in known.values() if k is not root and Path(k["studio"]).resolve() == rec.resolve()), None)
        try:
            cards[int(c["card"])] = had or context_for(str(rec), rec)
        except (OSError, ValueError):
            continue
    return cards, len(cards) >= 2


def run_option(cmd, studio, ask=None, timeout=180):
    """One of the report's options (report_options.py), in a fresh process, so a server that has been up for days
    does it with the code on disk. Returns what it printed as its last line (a dict), or None."""
    r = subprocess.run([sys.executable, str(HERE / "report_options.py"), cmd, str(studio)],
                       input=json.dumps(ask or {}), capture_output=True, encoding="utf-8", errors="replace",
                       timeout=timeout, **quiet())
    try:
        out = json.loads((r.stdout or "").strip().splitlines()[-1])
        assert isinstance(out, dict)
        return out
    except (ValueError, IndexError, AssertionError):
        sys.stderr.write(f"option {cmd}: no answer (exit {r.returncode}): {(r.stderr or r.stdout or '').strip()[-300:]}\n")
        return None


class Handler(SimpleHTTPRequestHandler):
    studio = ""
    allowed = ()
    renames = None
    picks = None
    last_open = {}  # path -> time, so one click never opens two Finder windows
    root = None     # the backup this server was started for: {"studio", "session", "directory", "allowed", "renames", "picks"}
    cards = {}      # a shoot on several cards (shoot_report.py): card number -> the same for that card
    shoot = False   # ... and then /report.html is the shoot's page, each card at /card/N/
    stamp = None    # shoot.json as it was when the cards were last read
    sync = threading.Lock()

    @classmethod
    def sync_cards(cls, force=False):
        """Read the link to a shoot of several cards again when it has changed since it was last read: the
        report's own "This shoot continues on another card", or shoot_report.py link from the chat while this
        server is up. One look at one file per request; the cards are swapped in one step."""
        root = cls.root
        if not root:
            return
        now = shoot_stamp(root["studio"])
        if not force and now == cls.stamp:
            return
        with cls.sync:
            try:
                cards, shoot = read_cards(root, cls.cards)
            except Exception as ex:  # noqa: BLE001  (a link that cannot be read leaves the report as it was)
                sys.stderr.write(f"cards not read again: {ex.__class__.__name__}: {ex}\n")
                cls.stamp = now
                return
            cls.cards, cls.shoot, cls.stamp = cards, shoot, now

    def context(self):
        """Which backup this request is for. /card/2/<rest> is card 2 of the shoot (the prefix comes off the path, so
        every page and route is the same as for a backup on its own); anything else is the backup this server was
        started for, whose /report.html is the shoot's page when it is one card of a shoot. Sets this request's
        records, folders and workers, so a rename asked on card 2's section renames card 2's shoot."""
        self.sync_cards()
        ctx = self.root
        parts = urlsplit(self.path)
        m = CARD_PATH.match(parts.path)
        if m and int(m.group(1)) in self.cards:
            ctx = self.cards[int(m.group(1))]
            self.path = (m.group(2) or "/") + (("?" + parts.query) if parts.query else "")
        elif self.shoot and parts.path == "/report.html" and (Path(ctx["studio"]) / "shoot-report.html").exists():
            self.path = "/shoot-report.html" + (("?" + parts.query) if parts.query else "")
        if ctx:
            self.studio, self.directory, self.allowed = ctx["studio"], ctx["directory"], ctx["allowed"]
            self.renames, self.picks = ctx["renames"], ctx["picks"]
        self.ctx = ctx

    def ours(self):
        """Was this request sent to this server by its own name (127.0.0.1 or localhost, and this port)? The report
        is always opened that way. A web page on another site pointed at this computer by a trick of names still
        carries its own name in Host, and is refused before anything is looked at (it would otherwise read the
        backup's records: what they said for the client notes, the notes, the index). As the posting server and
        the editing queue's."""
        port = self.server.server_address[1]
        host = (self.headers.get("Host") or "").strip().lower()
        if host in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return True
        self.send_error(HTTPStatus.FORBIDDEN)
        try:
            sys.stderr.write(f"refused: a request for {urlsplit(self.path).path[:60]!r} named another host ({host[:80]!r})\n")
        except Exception:  # noqa: BLE001  (the log is only for reading a miss later; the answer has gone out)
            pass
        return False

    def foreign(self):
        """Is this ask from another website? The browser itself says where an ask comes from: Sec-Fetch-Site, and
        an Origin that is not this server's own. (A plain ask with neither, as a command or a test makes, is not.)"""
        if (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return True
        origin = (self.headers.get("Origin") or "").strip().lower()
        port = self.server.server_address[1]
        return bool(origin) and origin not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}")

    def do_HEAD(self):
        # the report's own "has it been rebuilt?" check asks for report.html this way, every 4 seconds
        if self.ours():
            self.context()
            if urlsplit(self.path).path in ("/report.html", "/shoot-report.html"):
                self.found_first()
            super().do_HEAD()

    def found_first(self):
        for one in {str((c or {}).get("studio") or "") for c in [self.root, *self.cards.values()]} - {""} if self.shoot else {str(self.studio)}:
            say_what_was_found(one)

    def list_directory(self, path):
        # Never a bare list of the backup's records (Dustin, Nov 5: the pane's play button opened the server's
        # bare address and he got "Directory listing for /" with index.json and manifest.json in it).
        self.send_error(HTTPStatus.NOT_FOUND, "Nothing to show here")
        return None

    def do_GET(self):
        if not self.ours():
            return
        self.context()
        parts = urlsplit(self.path)
        if fresh.page_path(parts.path) and fresh.stale() and fresh.restart(self):
            return
        if parts.path in ("/report.html", "/shoot-report.html"):
            self.found_first()
        if parts.path == look.FONT_ROUTE:
            # the report's font: the plugin's own DM Sans (look.py), never a file from the backup's folder
            return look.serve_font(self, parts.query)
        if parts.path in ("", "/"):
            # the bare address is the report (relative, so /card/2/ goes to card 2's own report, not the shoot's page)
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", "report.html")
            self.end_headers()
            return
        if parts.path == "/which":
            body = json.dumps({"studio": self.studio}).encode()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if parts.path == "/rename-status":
            body = json.dumps(self.renames.state if self.renames else {}).encode()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if parts.path == "/join-status":
            # how "Put them in one folder instead" stands (v35): words only
            if self.foreign():
                return self.send_error(HTTPStatus.FORBIDDEN)
            return self.answer(self.renames.join_state() if self.renames else {"state": "none"})
        if parts.path == "/picks-status":
            body = json.dumps(self.picks.state if self.picks else {}).encode()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if parts.path == "/peeks-more":
            # the report's "Show me more": the close-look shortlist for one shoot, with previews
            sid = parse_qs(parts.query).get("shoot", [""])[0][:40]
            try:
                import peek_sheets
                c = peek_sheets.candidates(self.picks.session if self.picks else self.directory, sid,
                                           everything=parse_qs(parts.query).get("all", [""])[0] == "1")
            except Exception as ex:  # noqa: BLE001
                c = None
                sys.stderr.write(f"peeks-more: {ex}\n")
            body = json.dumps(c or {"error": "nothing to show for that shoot"}).encode()
            self.send_response(HTTPStatus.OK if c else HTTPStatus.NOT_FOUND)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if parts.path in ("/second-drives", "/second-status", "/other-backups", "/naming", "/next-drives") and self.foreign():
            # These list drives and backups by name, and second-status may start the second copy's catch-up (renames
            # on the second drive): only ever for this report's own page, never for an ask from another website.
            return self.send_error(HTTPStatus.FORBIDDEN)
        if parts.path in ("/second-drives", "/second-status"):
            return self.second(parts)
        if parts.path in ("/other-backups", "/naming", "/next-drives"):
            return self.option_list(parts.path)
        if parts.path == "/name-shoots-url":
            # the report's "Put these shoots in one folder": the Name your shoots page for THIS backup (name_shoots.py,
            # on the Assistant's own page server, started if it is not up). An address on this computer, never a path.
            if (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
                return self.answer({"url": None}, HTTPStatus.FORBIDDEN)
            try:
                import name_shoots
                url = name_shoots.url_for(self.studio, again=True)
            except (Exception, SystemExit) as ex:  # noqa: BLE001  (a press must always get an answer)
                sys.stderr.write(f"name-shoots-url: {ex.__class__.__name__}: {ex}\n")
                url = None
            return self.answer({"url": url}, HTTPStatus.OK if url else HTTPStatus.SERVICE_UNAVAILABLE)
        if parts.path == "/queue-url":
            # the report's "Show my editing queue" link: the queue page's address, starting its server if it is not up
            url = queue_url()
            body = json.dumps({"url": url}).encode()
            self.send_response(HTTPStatus.OK if url else HTTPStatus.SERVICE_UNAVAILABLE)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        # The three older routes that open a folder window or play a clip are for this report's own page: another
        # website's ask is refused, as /open-shoot's is (the browser itself says where an ask comes from).
        if parts.path in ("/play", "/open-clips", "/open") and (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return self.send_error(HTTPStatus.FORBIDDEN)
        if parts.path in ("/play", "/open-clips"):
            return self.clips(parts)
        if parts.path == "/open-shoot":
            return self.open_shoot(parts)
        if parts.path != "/open":
            return super().do_GET()
        want = parse_qs(parts.query).get("path", [""])[0]
        target = Path(want).expanduser()
        # A PC only: a network path ("//computer/share", "\\computer\share", or Windows' own "\??\UNC\computer\share")
        # is refused as text, before resolve() or
        # is_dir() could look it up: asking Windows about one reaches out to that computer first (and offers it the
        # sign-in of whoever is using this one), and any web page can ask this server for one, even if it can't
        # read the answer. Unless, as text, it is one of the report's own folders or inside one: a photo drive on the
        # network, given a letter (Z:) or not, is written as \\computer\share\... in the records once the backup has
        # settled (Windows' own resolve() turns the letter into the computer's address), and its Open photo folder
        # opens as before. A drive letter is looked at as before. A Mac: as before.
        spelled = want.replace("\\", "/")
        network = (this_computer.WINDOWS and (spelled.startswith("//") or spelled.startswith("/??/"))
                   and not named_as_text(want, self.allowed))   # unproven on a real PC
        try:   # a name Windows cannot even look up (a stray ? or *) is simply not a folder this report names
            allowed = not network and any(target.resolve().is_relative_to(Path(a).resolve()) for a in self.allowed)
        except (OSError, ValueError):
            allowed = False
        if network:
            ok, words = False, "That isn't a folder this report names."
        elif not target.is_dir():
            ok, words = False, f"That folder isn't there right now. Is {this_computer.drive_words(target) or 'the drive'} plugged in?"
        elif not allowed or on_a_card(target.resolve(), self.studio):
            ok, words = False, "That isn't a folder this report names."
        else:
            now = time.monotonic()
            # Never opened yet, or more than a second ago. (Apple's own Python counts this clock from the server's
            # start, so a click in its first second was taken for a second click and nothing opened.)
            last = self.last_open.get(str(target))
            if last is None or now - last > 1.0:
                ok, why = show_in_finder(target)  # opens it and brings Finder to the front when macOS allows
                name = target.name or str(target)
                APP = this_computer.FILES_APP   # "Finder" on a Mac, "File Explorer" on a PC
                words = (f"Opened {name} in {APP}, behind this window. Click {APP} in {this_computer.APP_BAR} to see it." if why == "behind"
                         else f"Opened {name} in {APP}.") if ok else f"Couldn't open {APP}. The folder is {target}. ({why})"
            else:
                ok, words = True, f"Opened {target.name or str(target)} in {this_computer.FILES_APP}."
            self.last_open[str(target)] = now
        print(f"open asked: {target} -> {'ok' if ok else 'no'}: {words}", flush=True)
        out = json.dumps({"ok": ok, "words": words}).encode()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(out)

    def answer(self, obj, code=HTTPStatus.OK):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def second(self, parts):
        """The report's Make a second copy (Dustin, Nov 19). Relative routes, so they work inside /card/N/ too.
        GET second-drives: the drives it could go on, each {"i", "name", "free"}: a name and its room, never a
        path. GET second-status: how the copy stands, from second-copy.json in the records and whether its job is
        alive (second_copy.status), so a page that is reloaded picks a running copy up again."""
        try:
            import second_copy
            if parts.path == "/second-status":
                st = second_copy.status(self.studio)
                if st.pop("catch", False):
                    # its drive was out when a shoot was renamed, and is in now: the copy takes the new folders and
                    # names (second_copy.py follow, a job of its own; one at a time, by second_copy's own lock)
                    now = time.monotonic()
                    if now - getattr(Handler, "caught", -60.0) > 20:
                        Handler.caught = now
                        with open(fresh.server_log("second copy"), "a", encoding="utf-8") as fh:
                            job = this_computer.popen_detached([sys.executable, str(HERE / "second_copy.py"), "follow", self.studio],
                                                               stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT)
                        threading.Thread(target=job.wait, daemon=True).start()
                if st.get("state") == "done" and st.get("name"):
                    # her words for a copy that is made (v35, item 9): in the box, and on the line that stays
                    import report_page
                    st["made"] = report_page.V35["two_done"].format(drive=st["name"])      # (only on second_copy.status's own "done": D2, D22)
                    try:
                        manifest = json.loads((Path(self.studio) / "manifest.json").read_text(encoding="utf-8"))
                        st["both"] = report_page.two_copies_words(manifest, second_copy.has_second(manifest) or manifest.get("second") or "")
                    except (OSError, ValueError):
                        pass
                return self.answer(st)
            rows = second_copy.offered_drives(self.studio)
            import report_page
            # D5 (v26 drive safety): a drive in a card reader is shown with one plain line; the press on it is their yes
            return self.answer({"drives": [dict({"i": i, "name": r["name"], "free": r["free"]},
                                                **({"confirm": True, "line": report_page.reader_line(r)} if r.get("confirm") else {}))
                                           for i, r in enumerate(rows)]})
        except Exception as ex:  # noqa: BLE001  (a press must always get an answer; the reason goes to the log)
            sys.stderr.write(f"{parts.path}: {ex.__class__.__name__}: {ex}\n")
            if parts.path == "/second-status":
                return self.answer({"state": "none", "done": 0, "total": 0, "name": "", "card": False, "line": "",
                                    "behind": "", "old": False})
            return self.answer({"drives": []})

    def second_copy(self, path):
        """POST second-copy {"drive": <index>, "name": <that drive's name>, "always": bool}: start the copy.
        Behind the pickers' same-page-only guard, as every POST is (do_POST). The page never sends a path: the server lists the drives again
        and the name must be the one at that index, so a drive plugged in or pulled since the panel was drawn can
        never be copied onto by mistake. The questions asked before a byte is written are second_copy.py's own
        (--check), in a fresh process; then the job is started on its own, so it outlives this server."""
        import arrange
        import report_page
        import second_copy
        W = report_page.OUR_WORDS
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length"))) or b"{}")
            i, name, always = d["drive"], d["name"], d.get("always", False)
            names = d.get("path", [])        # v41: a folder on that drive, as folder names from its top
            assert type(i) is int and isinstance(name, str) and isinstance(always, bool) and isinstance(names, list)
        except (ValueError, KeyError, AssertionError, TypeError):
            return self.answer({"ok": False, "words": arrange.NOT_UNDERSTOOD}, HTTPStatus.BAD_REQUEST)
        try:
            rows = second_copy.offered_drives(self.studio)
            if not (0 <= i < len(rows)) or rows[i]["name"] != name:
                return self.answer({"ok": False, "words": W["sc_changed"]}, HTTPStatus.CONFLICT)
            if rows[i].get("confirm") and d.get("asked") is not True:       # D5: never without their yes
                return self.answer({"ok": False, "words": report_page.reader_line(rows[i])}, HTTPStatus.CONFLICT)
            to = rows[i]["path"]
            if names:
                import backup_popup
                try:
                    to = str(backup_popup._limited(lambda: backup_popup.walk(rows[i]["path"], names), backup_popup.LIST_SECONDS + 2))
                except backup_popup.Refused as r:
                    return self.answer({"ok": False, "words": r.words}, HTTPStatus.CONFLICT)
            cmd = [sys.executable, str(HERE / "second_copy.py"), self.studio, "--to", to] + (["--asked"] if rows[i].get("confirm") else [])
            r = subprocess.run(cmd + ["--check", "--json"], capture_output=True, encoding="utf-8", errors="replace",
                               timeout=120, **quiet())
            said = json.loads((r.stdout or "").strip().splitlines()[-1])
            if said.get("state") != "ready":
                return self.answer({"ok": False, "words": str(said.get("words") or W["sc_cant"])})
            with open(fresh.server_log("second copy"), "a", encoding="utf-8") as fh:   # the job keeps its own copy of the handle
                # ("always" is only listened to with second_copy.REMEMBER_SECOND on: the drive is asked each time)
                job = this_computer.popen_detached(cmd + (["--always"] if always and second_copy.REMEMBER_SECOND else []),
                                                   stdin=subprocess.DEVNULL,
                                                   stdout=fh, stderr=subprocess.STDOUT)
            threading.Thread(target=job.wait, daemon=True).start()   # so a finished job leaves nothing behind
            sys.stderr.write(f"second copy asked: {name!r} ({len(names)} folder(s) down) always={always}\n")
            return self.answer({"ok": True, "words": W["sc_starting"].format(drive=name)})
        except Exception as ex:  # noqa: BLE001
            sys.stderr.write(f"second-copy: {ex.__class__.__name__}: {ex}\n")
            return self.answer({"ok": False, "words": W["sc_cant"]})

    def second_folders(self, path):
        """v41 (Nicole, Dec 14: pick the folder on the second drive). POST second-folders {"drive", "name", "path"}:
        the folders in there; POST second-folder-new {..., "new"}: + New folder. The drive is checked again by its
        place in the list AND its name (as second-copy does); the folders are the backup box's own browser rules
        (backup_popup.walk: exact names, never a link, never off the drive). Never a path to the page."""
        import arrange
        import backup_popup
        import second_copy
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length"))) or b"{}")
            i, name, names = d["drive"], d["name"], d.get("path", [])
            assert type(i) is int and isinstance(name, str) and isinstance(names, list)
            assert set(d) <= {"drive", "name", "path", "new"} and (("new" in d) == (path == "/second-folder-new"))
        except (ValueError, KeyError, AssertionError, TypeError):
            return self.answer({"ok": False, "words": arrange.NOT_UNDERSTOOD}, HTTPStatus.BAD_REQUEST)
        try:
            rows = second_copy.offered_drives(self.studio)
            if not (0 <= i < len(rows)) or rows[i]["name"] != name:
                import report_page
                return self.answer({"ok": False, "words": report_page.OUR_WORDS["sc_changed"]}, HTTPStatus.CONFLICT)
            if path == "/second-folders":
                return self.answer(backup_popup.folders_in(rows[i]["path"], names))
            return self.answer(backup_popup.new_folder_in(rows[i]["path"], names, d["new"]))
        except backup_popup.Refused as r:
            return self.answer({"ok": False, "words": r.words}, r.code)
        except Exception as ex:  # noqa: BLE001
            sys.stderr.write(f"{path}: {ex.__class__.__name__}: {ex}\n")
            return self.answer({"ok": False, "words": backup_popup.W("didnt_work")})

    def naming_line(self):
        """How "Rename this backup's shoots to match" stands, for the line beside its button: {"line", "busy"}
        from the rename queue's own states, so a page that reloads itself (the report is rebuilt after every
        rename) picks the line up again. Nothing once it has been done for a few minutes."""
        import report_page
        W = report_page.OUR_WORDS
        nm = (getattr(self, "ctx", None) or {}).get("naming")
        if not nm or not self.renames:
            return {}
        with self.renames.lock:
            states = [dict(self.renames.state.get(i) or {}) for i in nm["ids"]]
        busy = any(st.get("state") in ("queued", "running") for st in states)
        if busy:
            done = sum(1 for st in states if st.get("state") in ("done", "problem"))
            return {"busy": True, "line": W["nm_renaming"].format(done=done, total=len(states))}
        nm.setdefault("ended", time.monotonic())
        if time.monotonic() - nm["ended"] > NAMING_SHOWN:
            return {}
        if any(st.get("state") != "done" for st in states):
            return {"busy": False, "line": W["nm_problem"]}
        return {"busy": False, "line": W["nm_done"].format(example=nm["example"])}

    def option_list(self, path):
        """GET other-backups, naming, next-drives: what a panel shows when it opens (report_options.py). Names,
        days, counts and places in a list; never a path. Relative routes, so they work inside /card/N/ too."""
        empty = {"/other-backups": {"backups": []}, "/naming": {"current": 0, "ways": [], "shoots": 0}, "/next-drives": {"drives": []}}[path]
        try:
            out = run_option(path.lstrip("/"), self.studio, timeout=60) or empty
            if path == "/naming":
                out = dict({k: out.get(k) for k in ("current", "ways", "shoots")}, **self.naming_line())
            else:
                out = {k: out.get(k) or [] for k in empty}
        except Exception as ex:  # noqa: BLE001  (a press must always get an answer; the reason goes to the log)
            sys.stderr.write(f"{path}: {ex.__class__.__name__}: {ex}\n")
            out = empty
        return self.answer(out)

    def option_post(self, path, d):
        """POST link-card {"backup": <index>, "name"}, naming {"offered": 1|2, "apply": bool}, next-drive
        {"drive": <index>, "name"}. Already through the same-page-only guard (do_POST). The page never sends a
        path; report_options.py makes its list again and the name must still be the one at that place."""
        import report_page
        W = report_page.OUR_WORDS
        try:
            if path == "/link-card":
                out = run_option("link", self.studio, {"backup": d.get("backup"), "name": d.get("name")}) or {"ok": False, "words": W["oc_cant"]}
                if out.get("ok"):
                    self.sync_cards(force=True)     # /report.html is the shoot's page from this answer on
                sys.stderr.write(f"link-card asked: {d.get('name')!r} -> {'ok' if out.get('ok') else 'no'}\n")
            elif path == "/naming":
                out = run_option("set-naming", self.studio, {"offered": d.get("offered"), "apply": d.get("apply", False)}) or {"ok": False, "words": W["nm_cant"]}
                todo = [(str(i)[:40], " ".join(str(n).split())[:120]) for i, n in (out.get("rename") or []) if i and n] if out.get("ok") else []
                if todo and self.renames and getattr(self, "ctx", None):
                    self.ctx["naming"] = {"ids": [i for i, _ in todo], "example": str(out.get("example") or "")}
                    for i, n in todo:
                        self.renames.ask(i, n)
                    out["busy"] = True
                sys.stderr.write(f"naming asked: {d.get('offered')!r} apply={d.get('apply')!r} -> {len(todo)} to rename\n")
            else:
                out = run_option("set-next-drive", self.studio, {"drive": d.get("drive"), "name": d.get("name")}) or {"ok": False, "words": W["opt_cant"]}
                sys.stderr.write(f"next-drive asked: {d.get('name')!r} -> {'ok' if out.get('ok') else 'no'}\n")
        except Exception as ex:  # noqa: BLE001
            sys.stderr.write(f"{path}: {ex.__class__.__name__}: {ex}\n")
            out = {"ok": False, "words": W["opt_cant"]}
        return self.answer({k: out[k] for k in ("ok", "words", "again", "busy") if k in out})

    def v35_post(self, path, d):
        """The report's v35 presses, already through the same-page-only guard (do_POST). The page sends a shoot's id
        and a name, or nothing at all; never a path.
          POST rename-files {"shoot": id, "name": text}   that one shoot's files take the name (queued; the page
                                                          follows rename-status under "files:<id>")
          POST join-all {}                                 every shoot of this backup into one folder (queued; the
                                                          page follows join-status)
          POST next-card {"kind": "next" | "new"}          the next card goes on this backup's report (a note, see
                                                          next_card.py), or no card does; answers the address of
                                                          the Your backups page with the Back up a card
                                                          box open (report_page.NEXT_CARD_AT)"""
        import first_look
        import report_page
        try:
            if path == "/rename-files":
                shoot, name = d.get("shoot"), d.get("name")
                if not (isinstance(shoot, str) and isinstance(name, str) and shoot and len(shoot) <= 40 and len(name) <= 200 and set(d) <= {"shoot", "name"}):
                    return self.answer({"ok": False, "words": arrange_words()}, HTTPStatus.BAD_REQUEST)
                import rename_shoot
                if not rename_shoot.file_base(name):
                    return self.answer({"ok": False, "words": first_look.OUR_V35["files_type"]}, HTTPStatus.BAD_REQUEST)
                if not self.known_shoot(shoot):
                    return self.answer({"ok": False, "words": first_look.OUR_WORDS["no_shoot"]}, HTTPStatus.NOT_FOUND)
                self.renames.ask(shoot, " ".join(name.split())[:120], kind="files")
                sys.stderr.write(f"rename-files asked: {shoot}\n")
                return self.answer({"ok": True})
            if path == "/join-all":
                if d:
                    return self.answer({"ok": False, "words": arrange_words()}, HTTPStatus.BAD_REQUEST)
                self.renames.ask("", "", kind="join")
                sys.stderr.write("join-all asked\n")
                return self.answer({"ok": True})
            kind = d.get("kind")
            if kind not in ("next", "new") or set(d) != {"kind"}:
                return self.answer({"ok": False, "words": arrange_words()}, HTTPStatus.BAD_REQUEST)
            import next_card
            if kind == "next":
                next_card.note(self.root["studio"] if self.root else self.studio)
            else:
                next_card.clear()
            url = None
            if not this_computer.no_windows():      # (inside a test no page server is started: the note is what is checked)
                try:
                    import edit_queue
                    base = edit_queue.posting_up()
                    url = f"{base}{report_page.NEXT_CARD_AT}" if base else None
                except (Exception, SystemExit) as ex:  # noqa: BLE001
                    sys.stderr.write(f"next-card: {ex.__class__.__name__}: {ex}\n")
            sys.stderr.write(f"next-card asked: {kind} -> {'ok' if url else 'no page'}\n")
            return self.answer({"ok": bool(url), "url": url, "words": "" if url else report_page.OUR_V35["next_cant"]})
        except Exception as ex:  # noqa: BLE001  (a press must always get an answer; the reason goes to the log)
            sys.stderr.write(f"{path}: {ex.__class__.__name__}: {ex}\n")
            return self.answer({"ok": False, "words": first_look.OUR_V35["one_cant"]})

    def known_shoot(self, sid):
        """Is this one of the backup's own shoots, filed in a folder? (So a press can only ever name one of them.)"""
        try:
            from where import locate
            _, records = locate(self.studio)
            return any(s.get("id") == sid and s.get("folder") for s in json.loads((records / "shoots.json").read_text(encoding="utf-8"))["shoots"])
        except (Exception, SystemExit):  # noqa: BLE001
            return False

    def open_shoot(self, parts):
        """GET /open-shoot?shoot=<id>: each shoot's own "Open this folder" on the report (Nicole, Nov 13). The page
        sends the shoot's id and nothing else; the folder is the one the backup's records name for that shoot today
        (a rename or a settle is followed), and it must sit inside the place the backup's photos are in. Another
        website's ask is refused. A folder that is not there gets the line the Back up a card screen says for it."""
        if (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return self.send_error(HTTPStatus.FORBIDDEN)
        import first_look
        sid = parse_qs(parts.query).get("shoot", [""])[0][:40]
        ok, words = False, first_look.OUR_WORDS["no_shoot"]
        try:
            from where import locate
            root, records = locate(self.studio)
            shoot = next((s for s in json.loads((records / "shoots.json").read_text(encoding="utf-8"))["shoots"] if s.get("id") == sid), None)
            folder = (shoot or {}).get("folder")
            if sid and folder and isinstance(folder, str):
                root = Path(root)
                target = root / folder
                inside = target.resolve() != root.resolve() and target.resolve().is_relative_to(root.resolve())
                now = time.monotonic()
                last = self.last_open.get(str(target))
                if not inside:
                    pass                                   # not a shoot's own folder: the first answer stands
                elif not root.is_dir():
                    words = first_look.WORDS["unplugged"].format(drive=this_computer.drive_words(root) or "another drive")
                elif not target.is_dir():
                    words = first_look.WORDS["moved"].format(files_app=this_computer.FILES_APP)
                elif last is not None and now - last <= 1.0:
                    ok, words = True, f"Opened {target.name} in {this_computer.FILES_APP}."   # the second half of a double click
                else:
                    ok, why = show_in_finder(target)
                    APP = this_computer.FILES_APP
                    words = (f"Opened {target.name} in {APP}, behind this window. Click {APP} in {this_computer.APP_BAR} to see it." if why == "behind"
                             else f"Opened {target.name} in {APP}.") if ok else f"Couldn't open {APP}. ({why})"
                    self.last_open[str(target)] = now
        except Exception as e:  # noqa: BLE001  (a click must always get an answer in plain words)
            ok, words = False, "Something went wrong opening that. Tell the Assistant and it'll sort it out."
            print(f"open-shoot asked: failed: {e.__class__.__name__}: {e}", flush=True)
        print(f"open asked: /open-shoot {sid!r} -> {'ok' if ok else 'no'}: {words}", flush=True)
        out = json.dumps({"ok": ok, "words": words}).encode()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(out)

    def clips(self, parts):
        """GET /play?file=<a clip, as the backup's records spell it>: play it in the computer's own video player.
        GET /open-clips?shoot=<id>: open the folder that shoot's video clips are in. Neither takes a place on the
        drive from the page: the clip must be one the records list, and the folder is worked out from the records."""
        q = parse_qs(parts.query)
        ok, words = False, ("That isn't a video clip this report names." if parts.path == "/play"
                            else "I couldn't find that shoot's video clips.")
        try:
            from where import locate
            root, records = locate(self.studio)
            index = json.loads((records / "index.json").read_text(encoding="utf-8")).get("photos", [])
            target = None
            if parts.path == "/play":
                want = q.get("file", [""])[0]
                if any(p.get("file") == want and clips.is_clip(p) for p in index):
                    target = root / want
            else:
                sid = q.get("shoot", [""])[0]
                groups = {g["id"]: g for g in json.loads((records / "groups.json").read_text(encoding="utf-8"))["groups"]}
                shoot = next((s for s in json.loads((records / "shoots.json").read_text(encoding="utf-8"))["shoots"] if s.get("id") == sid), None)
                listed = {p.get("file") for p in index}
                mine = [f for g in (shoot or {}).get("groups", []) if g in groups for f in groups[g].get("files", []) if clips.is_clip(f) and f in listed]
                folders = {Path(f).parent for f in mine}
                if folders:   # the Videos folder, or the shoot's own folder when its clips sit right in it
                    target = root / (folders.pop() if len(folders) == 1 else Path(Path(mine[0]).parts[0]))
            if target is not None:
                there = target.is_file() if parts.path == "/play" else target.is_dir()
                now = time.monotonic()
                last = self.last_open.get(str(target))
                if not there:
                    words = f"That {'video clip' if parts.path == '/play' else 'folder'} isn't there right now. Is {this_computer.drive_words(target) or 'the drive'} plugged in?"
                elif last is not None and now - last <= 1.0:
                    ok, words = True, ""   # the second half of a double click: already opening
                elif parts.path == "/play":
                    ok, why = open_in_player(target)
                    words = ("Playing in your video player. If you don't see it, it opened behind this window."
                             if ok else f"Couldn't open your video player. ({why})")
                else:
                    ok, why = show_in_finder(target)
                    APP = this_computer.FILES_APP
                    name = target.name or str(target)
                    words = (f"Opened {name} in {APP}, behind this window. Click {APP} in {this_computer.APP_BAR} to see it." if why == "behind"
                             else f"Opened {name} in {APP}.") if ok else f"Couldn't open {APP}. ({why})"
                self.last_open[str(target)] = now
        except Exception as e:  # noqa: BLE001  (a click must always get an answer in plain words)
            ok, words = False, "Something went wrong opening that. Tell the Assistant and it'll sort it out."
            print(f"clips asked: {parts.path} failed: {e.__class__.__name__}: {e}", flush=True)
        print(f"open asked: {parts.path} -> {'ok' if ok else 'no'}: {words}", flush=True)
        out = json.dumps({"ok": ok, "words": words}).encode()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(out)

    def do_POST(self):
        """The page sends one name to rename right away: {"shoot": id, "name": name} to /rename (queued, run one at a
        time). The older /names takes {shoot id: name} and only keeps them in _studio/names.json for Claude."""
        if not self.ours():
            return
        self.context()
        path = urlsplit(self.path).path
        # Every POST is for this report's own page (Nov 19): the pickers' same-page-only check (this server's
        # own name, an Origin that is this server when one is sent, JSON, a stated length under the cap), and
        # another website's press refused. Checked before a byte of the body is read or anything is changed.
        # The page's routes are relative, so a press inside /card/N/ carries the same Origin and passes.
        import arrange
        refused = arrange.guard(self, "application/json", POST_CAP, path)
        if refused is None and (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            refused = (403, arrange.NOT_UNDERSTOOD)
        if refused:
            arrange._drain(self)
            sys.stderr.write(f"refused: a POST to {path[:40]!r} that is not this report's own page ({refused[0]})\n")
            return self.answer({"ok": False, "words": refused[1]}, refused[0])
        if path == "/second-copy":
            return self.second_copy(path)
        if path in ("/second-folders", "/second-folder-new"):
            return self.second_folders(path)
        if path in ("/link-card", "/naming", "/next-drive"):
            try:
                d = json.loads(self.rfile.read(int(self.headers.get("Content-Length"))) or b"{}")
                assert isinstance(d, dict)
            except (ValueError, AssertionError, TypeError):
                return self.answer({"ok": False, "words": arrange.NOT_UNDERSTOOD}, HTTPStatus.BAD_REQUEST)
            return self.option_post(path, d)
        if path in ("/rename-files", "/join-all", "/next-card"):
            try:
                d = json.loads(self.rfile.read(int(self.headers.get("Content-Length"))) or b"{}")
                assert isinstance(d, dict)
            except (ValueError, AssertionError, TypeError):
                return self.answer({"ok": False, "words": arrange.NOT_UNDERSTOOD}, HTTPStatus.BAD_REQUEST)
            return self.v35_post(path, d)
        if path == "/rename":
            try:
                n = int(self.headers.get("Content-Length", "0"))
                d = json.loads(self.rfile.read(n) or b"{}")
                shoot, name = str(d["shoot"])[:40], " ".join(str(d["name"]).split())[:120]
                assert shoot and name
            except (ValueError, KeyError, AssertionError, TypeError):
                self.send_error(HTTPStatus.BAD_REQUEST, "expected {shoot, name}")
                return
            self.renames.ask(shoot, name)
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"queued")
            sys.stderr.write(f"rename asked: {shoot} -> {name}\n")
            return
        if path == "/queue":
            # the report's "Add to my editing queue" button: {"shoot": id, "due": "YYYY-MM-DD"}
            try:
                n = int(self.headers.get("Content-Length", "0"))
                d = json.loads(self.rfile.read(n) or b"{}")
                shoot, due = str(d["shoot"])[:40], str(d["due"])[:10]
                assert shoot and due
            except (ValueError, KeyError, AssertionError, TypeError):
                self.send_error(HTTPStatus.BAD_REQUEST, "expected {shoot, due}")
                return
            try:
                import edit_queue
                if hasattr(edit_queue, "add_night_shoot"):
                    # N42 (v26 drive safety): added under the list's own lock (edit_queue.update), the pictures copied before it
                    entry, new, _ = edit_queue.add_night_shoot(self.directory, shoot, due)
                else:
                    q = edit_queue.load()
                    entry, new = edit_queue.add_from_night(q, self.directory, shoot, due)
                    edit_queue.save(q)
                    edit_queue.write_page(q)
                words = f"Added to your queue: {entry['name']}, {edit_queue.due_words(entry['due'])}."
                out = {"ok": True, "due": entry["due"], "words": words}
            except (SystemExit, OSError) as ex:     # (N42: OSError, the list is in use or could not be saved)
                self.send_error(HTTPStatus.BAD_REQUEST, str(ex)[:200])
                return
            body = json.dumps(out).encode()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            sys.stderr.write(f"queue: {shoot} due {due}\n")
            return
        if path == "/peeks-again":
            # "Pick again" with a note: remembered for Claude, kept as taste
            try:
                n = int(self.headers.get("Content-Length", "0"))
                d = json.loads(self.rfile.read(n) or b"{}")
                shoot, note = str(d["shoot"])[:40], " ".join(str(d.get("note", "")).split())[:500]
                assert shoot
                import peek_sheets
                peek_sheets.ask_again(self.picks.session if self.picks else self.directory, shoot, note)
            except (ValueError, KeyError, AssertionError, TypeError) as ex:
                self.send_error(HTTPStatus.BAD_REQUEST, str(ex)[:100])
                return
            words = ("Got it. Next time you say anything to me, I'll have another go at these" + (" with that in mind." if note else "."))
            body = json.dumps({"ok": True, "words": words}).encode()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            sys.stderr.write(f"peeks-again: {shoot}: {note}\n")
            return
        if path == "/peeks-choose":
            # "Use these six": {"shoot": id, "nums": [..]} in their order, the first is the hero
            try:
                n = int(self.headers.get("Content-Length", "0"))
                d = json.loads(self.rfile.read(n) or b"{}")
                shoot = str(d["shoot"])[:40]
                nums = [int(x) for x in d["nums"]][:12]
                assert shoot and nums
            except (ValueError, KeyError, AssertionError, TypeError):
                self.send_error(HTTPStatus.BAD_REQUEST, "expected {shoot, nums}")
                return
            self.picks.ask(shoot, nums)
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"queued")
            sys.stderr.write(f"peeks-choose: {shoot}: {nums}\n")
            return
        if path != "/names":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        try:
            n = int(self.headers.get("Content-Length", "0"))
            names = json.loads(self.rfile.read(n) or b"{}")
            assert isinstance(names, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in names.items())
        except (ValueError, AssertionError):
            self.send_error(HTTPStatus.BAD_REQUEST, "expected {shoot id: name}")
            return
        clean = {k[:40]: " ".join(v.split())[:120] for k, v in names.items() if v.strip()}
        try:        # T19 (v26 drive safety): whole or not at all, the same bytes
            record_file.write_whole(Path(self.directory) / "names.json", clean, ensure_ascii=False)
        except OSError as ex:
            sys.stderr.write(f"names not saved: {ex}\n")
            self.send_error(HTTPStatus.INTERNAL_SERVER_ERROR, "the names could not be saved")
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"saved")
        sys.stderr.write(f"names saved: {clean}\n")

    def log_message(self, fmt, *args):  # quieter: only the opens
        if "/open" in str(args[0] if args else ""):
            sys.stderr.write("%s\n" % (fmt % args))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from where import locate
    _, studio = locate(a.session)

    Handler.root = context_for(a.session, studio)
    Handler.allowed, Handler.renames, Handler.picks = Handler.root["allowed"], Handler.root["renames"], Handler.root["picks"]
    Handler.studio = str(studio)
    # one card of a shoot on several cards (shoot_report.py): every card's records are served too, at /card/N/.
    # Read again whenever the link changes (Handler.sync_cards), so a card joined from the report shows at once.
    Handler.sync_cards(force=True)
    # the asked-for port, or the next free one: another session's server may be holding it
    srv = None
    for port in range(a.port, a.port + 20):
        try:
            srv = fresh.Server(("127.0.0.1", port), partial(Handler, directory=str(studio)))  # Python's own on a Mac
            break
        except OSError:
            continue
    if not srv:
        sys.exit(f"STOP: no free port between {a.port} and {a.port + 19}.")
    try:  # where this backup's report can be found, for the home page's "See the report"
        (studio / "report-url.txt").write_text(f"http://127.0.0.1:{port}/report.html\n", encoding="utf-8")
    except OSError:
        pass
    print(f"Report: http://127.0.0.1:{port}/report.html", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
