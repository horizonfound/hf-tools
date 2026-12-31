#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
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
import brand
import clips
import studio_file
import record_file
import fresh
import look
import this_computer
this_computer.utf8_output()


HERE = Path(__file__).resolve().parent


def quiet():
    return {"creationflags": 0x08000000} if this_computer.WINDOWS else {}


SAYS_WHAT_TO_DO = ("Pick a different name", "Pick another name", "Take it out of your queue first", "Try this again when it's done",
                   "Try again when it's done", "Type a name", "So the file names stay as they are",
                   "unlock it and try again", "Tell the Assistant, and it will look", "Free some space",
                   "Tell the Assistant, and it will take a look", "Check it, then try again", "Try again in a moment",
                   "changed anything. Tell the Assistant")
JOIN_SHOWN = 180


HOLD_AGAIN = 240


class Renames:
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
            if self.hold is None:
                self.hold = fresh.hold("renames")
            if not self.worker or self.ended or not self.worker.is_alive():
                self.ended = False
                self.worker = threading.Thread(target=self._run, daemon=True)
                self.worker.start()

    def _busy(self):
        return any(v["state"] == "running" for v in self.state.values())

    def join_state(self):
        with self.lock:
            st = dict(self.state.get("join") or {})
        if not st:
            return {"state": "none"}
        if st.get("state") == "done" and time.monotonic() - st.get("ended", time.monotonic()) > JOIN_SHOWN:
            return {"state": "none"}
        return {k: st[k] for k in ("state", "line", "ok") if k in st}

    def _renew(self):
        was, self.hold = self.hold, fresh.hold("renames")
        if was is not None:
            was.release()

    def _keep_holding(self, over):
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
                    self.ended = True
                    return
                self._renew()
                key, kind, shoot_id, name = self.queue.pop(0)
                self.state[key] = {"state": "running", "name": name,
                                   "line": {"folder": O["folder_working"], "files": O["files_working"], "join": O["one_working"]}[kind]}
            if kind == "join":
                cmd = [sys.executable, str(HERE / "join_shoots.py"), self.session, "--all"]
            elif kind == "files":
                cmd = [sys.executable, str(HERE / "rename_shoot.py"), self.session, "--shoot", shoot_id, "--files=" + name]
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
                still = first_look.join_left(self.studio)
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
                    try:
                        import rename_shoot
                        stand = rename_shoot.standing_words([x for x in rename_shoot.standing(self.studio) if not x.get("unreadable")])
                    except (Exception, SystemExit):
                        stand = ""
                if not why and kind == "join":
                    try:
                        import join_shoots
                        n = join_shoots.unproved(self.studio)
                        stand = (O["one_unproved_one"] if n == 1 else O["one_unproved"].format(n=f"{n:,}")) if n else ""
                    except (Exception, SystemExit):
                        stand = ""
                if stand:
                    why, tail = stand, ""
                elif not why or "/" in why or "\\" in why:
                    why = "Something stopped it, and nothing was lost."
                elif any(x in why for x in SAYS_WHAT_TO_DO):
                    tail = ""
                st = {"state": "problem", "line": why + tail}
            st["name"] = name
            with self.lock:
                self.state[key] = st
            try:
                rebuild_report(self.session)
            except Exception as ex:
                sys.stderr.write(f"report not rebuilt: {ex}\n")


def rebuild_report(session, only_pages=False):
    r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "report_page.py"), *(["--only-pages"] if only_pages else []), str(session)],
                       capture_output=True, encoding="utf-8", errors="replace", **quiet())
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[-300:])


_HURT_BUILT = {}


def built_unread(studio):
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
    try:
        studio = Path(studio)
        if built_unread(studio):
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
    except Exception as ex:
        sys.stderr.write(f"report not built again: {ex.__class__.__name__}: {ex}\n")


QUEUE_ROW = re.compile(r"class=['\"]queue['\"]")
QUEUE_WORDS = "The editing queue isn't part of the Assistant right now. Every shoot you've backed up is in Your backups."
REPORT_PAGES = ("report.html", "report-card.html", "shoot-report.html")
_QUEUE_SEEN, _QUEUE_LOCK, QUEUE_AGAIN = {}, threading.Lock(), 60.0


def old_page(text, base=""):
    if "name='report-look'" not in text or (not brand.EDITING_QUEUE and QUEUE_ROW.search(text) is not None):
        return True
    return bool(base) and "class='nv-links'" in text and f"href='{html.escape(base, quote=True)}/home'" not in text


def queue_gone(studio):
    studio = Path(studio)

    def times():
        out = []
        for name in REPORT_PAGES:
            try:
                st = (studio / name).stat()
                out.append((st.st_mtime_ns, st.st_size))
            except OSError:
                out.append(None)
        return out

    def any_old(which, base):
        return any(t and old_page((studio / name).read_text(encoding="utf-8"), base) for name, t in zip(REPORT_PAGES, which))

    with _QUEUE_LOCK:
        try:
            import report_page
            base = report_page.assistant_at()
            now, seen = times() + [base], _QUEUE_SEEN.get(str(studio))
            if seen and seen[0] == now and (seen[1] is None or time.monotonic() - seen[1] < QUEUE_AGAIN):
                return
            failed = None
            if any_old(now, base):
                try:
                    rebuild_report(studio, only_pages=True)
                except (RuntimeError, OSError) as ex:
                    sys.stderr.write(f"report not drawn again: {ex}\n")
                    failed = time.monotonic()
                now = times() + [base]
                if failed is None and any_old(now, base):
                    failed = time.monotonic()
            _QUEUE_SEEN[str(studio)] = (now, failed)
        except (OSError, ValueError) as ex:
            sys.stderr.write(f"report not looked at for the queue: {ex.__class__.__name__}: {ex}\n")


def log_name(studio):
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
    studio = Path(studio)
    f = studio / "report-url.txt"
    if this_computer.no_windows():
        return None

    def serving(url):
        try:
            d = json.loads(this_computer.open_local(url.rsplit("/", 1)[0] + "/which", timeout=1).read())
            return Path(d.get("studio", "")).resolve() == studio.resolve()
        except Exception:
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
    if this_computer.no_windows():
        return None
    try:
        import edit_queue
        f = edit_queue.HOME / "queue-url.txt"
        if f.exists():
            old = f.read_text(encoding="utf-8").strip()
            try:
                this_computer.open_local(old, timeout=1).read(1)
                return old
            except Exception:
                pass
        fresh.start_server([sys.executable, str(Path(__file__).resolve().parent / "edit_queue.py"), "serve"], "queue")
        for _ in range(40):
            time.sleep(0.1)
            if f.exists():
                url = f.read_text(encoding="utf-8").strip()
                try:
                    this_computer.open_local(url, timeout=1).read(1)
                    return url
                except Exception:
                    continue
    except Exception:
        pass
    return None


class Picks:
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
    import ntpath

    def whole(drive):
        if len(drive) == 2 and drive[1] == ":" and drive[0].isalpha():
            return True
        bits = drive[2:].split("\\") if drive.startswith("\\\\") else []
        return len(bits) == 2 and all(bits) and bits[0] not in ("?", ".")

    try:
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
    try:
        top = studio_file.is_card(folder)
        return top is not None and not Path(studio).resolve().is_relative_to(Path(top).resolve())
    except (OSError, ValueError):
        return False


CARD_PATH = re.compile(r"^/card/(\d+)(/.*)?$")
POST_CAP = 65536
NAMING_SHOWN = 180


def context_for(session, studio):
    studio = Path(studio)
    manifest = json.loads((studio / "manifest.json").read_text(encoding="utf-8"))
    return {"studio": str(studio), "directory": str(studio),
            "allowed": tuple(p for p in (manifest.get("source"), manifest.get("dest"), manifest.get("second")) if p),
            "renames": Renames(str(session), studio), "picks": Picks(str(session), studio), "naming": None}


def shoot_stamp(studio):
    try:
        st = (Path(studio) / "shoot.json").stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def read_cards(root, known=None):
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
    last_open = {}
    root = None
    cards = {}
    shoot = False
    stamp = None
    sync = threading.Lock()

    @classmethod
    def sync_cards(cls, force=False):
        root = cls.root
        if not root:
            return
        now = shoot_stamp(root["studio"])
        if not force and now == cls.stamp:
            return
        with cls.sync:
            try:
                cards, shoot = read_cards(root, cls.cards)
            except Exception as ex:
                sys.stderr.write(f"cards not read again: {ex.__class__.__name__}: {ex}\n")
                cls.stamp = now
                return
            cls.cards, cls.shoot, cls.stamp = cards, shoot, now

    def context(self):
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
        port = self.server.server_address[1]
        host = (self.headers.get("Host") or "").strip().lower()
        if host in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return True
        self.send_error(HTTPStatus.FORBIDDEN)
        try:
            sys.stderr.write(f"refused: a request for {urlsplit(self.path).path[:60]!r} named another host ({host[:80]!r})\n")
        except Exception:
            pass
        return False

    def foreign(self):
        if (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return True
        origin = (self.headers.get("Origin") or "").strip().lower()
        port = self.server.server_address[1]
        return bool(origin) and origin not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}")

    def do_HEAD(self):
        if self.ours():
            self.context()
            if urlsplit(self.path).path[1:] in REPORT_PAGES:
                self.found_first()
            super().do_HEAD()

    def found_first(self):
        for one in {str((c or {}).get("studio") or "") for c in [self.root, *self.cards.values()]} - {""} if self.shoot else {str(self.studio)}:
            say_what_was_found(one)
            queue_gone(one)

    def list_directory(self, path):
        self.send_error(HTTPStatus.NOT_FOUND, "Nothing to show here")
        return None

    def do_GET(self):
        if not self.ours():
            return
        self.context()
        parts = urlsplit(self.path)
        if fresh.page_path(parts.path) and fresh.stale() and fresh.restart(self):
            return
        if parts.path[1:] in REPORT_PAGES:
            self.found_first()
        if parts.path == look.FONT_ROUTE:
            return look.serve_font(self, parts.query)
        if parts.path in ("", "/"):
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
            sid = parse_qs(parts.query).get("shoot", [""])[0][:40]
            try:
                import peek_sheets
                c = peek_sheets.candidates(self.picks.session if self.picks else self.directory, sid,
                                           everything=parse_qs(parts.query).get("all", [""])[0] == "1")
            except Exception as ex:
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
            return self.send_error(HTTPStatus.FORBIDDEN)
        if parts.path in ("/second-drives", "/second-status"):
            return self.second(parts)
        if parts.path in ("/other-backups", "/naming", "/next-drives"):
            return self.option_list(parts.path)
        if parts.path == "/name-shoots-url":
            if (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
                return self.answer({"url": None}, HTTPStatus.FORBIDDEN)
            try:
                import name_shoots
                url = name_shoots.url_for(self.studio, again=True)
            except (Exception, SystemExit) as ex:
                sys.stderr.write(f"name-shoots-url: {ex.__class__.__name__}: {ex}\n")
                url = None
            return self.answer({"url": url}, HTTPStatus.OK if url else HTTPStatus.SERVICE_UNAVAILABLE)
        if parts.path == "/queue-url":
            if not brand.EDITING_QUEUE:
                return self.answer({"url": None, "ok": False, "words": QUEUE_WORDS}, HTTPStatus.GONE)
            url = queue_url()
            body = json.dumps({"url": url}).encode()
            self.send_response(HTTPStatus.OK if url else HTTPStatus.SERVICE_UNAVAILABLE)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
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
        spelled = want.replace("\\", "/")
        network = (this_computer.WINDOWS and (spelled.startswith("//") or spelled.startswith("/??/"))
                   and not named_as_text(want, self.allowed))
        try:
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
            last = self.last_open.get(str(target))
            if last is None or now - last > 1.0:
                ok, why = show_in_finder(target)
                name = target.name or str(target)
                APP = this_computer.FILES_APP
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
        try:
            import second_copy
            if parts.path == "/second-status":
                st = second_copy.status(self.studio)
                if st.pop("catch", False):
                    now = time.monotonic()
                    if now - getattr(Handler, "caught", -60.0) > 20:
                        Handler.caught = now
                        with open(fresh.server_log("second copy"), "a", encoding="utf-8") as fh:
                            job = this_computer.popen_detached([sys.executable, str(HERE / "second_copy.py"), "follow", self.studio],
                                                               stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT)
                        threading.Thread(target=job.wait, daemon=True).start()
                if st.get("state") == "done" and st.get("name"):
                    import report_page
                    st["made"] = report_page.V35["two_done"].format(drive=st["name"])
                    try:
                        manifest = json.loads((Path(self.studio) / "manifest.json").read_text(encoding="utf-8"))
                        st["both"] = report_page.two_copies_words(manifest, second_copy.has_second(manifest) or manifest.get("second") or "")
                    except (OSError, ValueError):
                        pass
                return self.answer(st)
            rows = second_copy.offered_drives(self.studio)
            import report_page
            return self.answer({"drives": [dict({"i": i, "name": r["name"], "free": r["free"]},
                                                **({"confirm": True, "line": report_page.reader_line(r)} if r.get("confirm") else {}))
                                           for i, r in enumerate(rows)]})
        except Exception as ex:
            sys.stderr.write(f"{parts.path}: {ex.__class__.__name__}: {ex}\n")
            if parts.path == "/second-status":
                return self.answer({"state": "none", "done": 0, "total": 0, "name": "", "card": False, "line": "",
                                    "behind": "", "old": False})
            return self.answer({"drives": []})

    def second_copy(self, path):
        import arrange
        import report_page
        import second_copy
        W = report_page.OUR_WORDS
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length"))) or b"{}")
            i, name, always = d["drive"], d["name"], d.get("always", False)
            names = d.get("path", [])
            assert type(i) is int and isinstance(name, str) and isinstance(always, bool) and isinstance(names, list)
        except (ValueError, KeyError, AssertionError, TypeError):
            return self.answer({"ok": False, "words": arrange.NOT_UNDERSTOOD}, HTTPStatus.BAD_REQUEST)
        try:
            rows = second_copy.offered_drives(self.studio)
            if not (0 <= i < len(rows)) or rows[i]["name"] != name:
                return self.answer({"ok": False, "words": W["sc_changed"]}, HTTPStatus.CONFLICT)
            if rows[i].get("confirm") and d.get("asked") is not True:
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
            with open(fresh.server_log("second copy"), "a", encoding="utf-8") as fh:
                job = this_computer.popen_detached(cmd + (["--always"] if always and second_copy.REMEMBER_SECOND else []),
                                                   stdin=subprocess.DEVNULL,
                                                   stdout=fh, stderr=subprocess.STDOUT)
            threading.Thread(target=job.wait, daemon=True).start()
            sys.stderr.write(f"second copy asked: {name!r} ({len(names)} folder(s) down) always={always}\n")
            return self.answer({"ok": True, "words": W["sc_starting"].format(drive=name)})
        except Exception as ex:
            sys.stderr.write(f"second-copy: {ex.__class__.__name__}: {ex}\n")
            return self.answer({"ok": False, "words": W["sc_cant"]})

    def second_folders(self, path):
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
        except Exception as ex:
            sys.stderr.write(f"{path}: {ex.__class__.__name__}: {ex}\n")
            return self.answer({"ok": False, "words": backup_popup.W("didnt_work")})

    def naming_line(self):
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
        empty = {"/other-backups": {"backups": []}, "/naming": {"current": 0, "ways": [], "shoots": 0}, "/next-drives": {"drives": []}}[path]
        try:
            out = run_option(path.lstrip("/"), self.studio, timeout=60) or empty
            if path == "/naming":
                out = dict({k: out.get(k) for k in ("current", "ways", "shoots")}, **self.naming_line())
            else:
                out = {k: out.get(k) or [] for k in empty}
        except Exception as ex:
            sys.stderr.write(f"{path}: {ex.__class__.__name__}: {ex}\n")
            out = empty
        return self.answer(out)

    def option_post(self, path, d):
        import report_page
        W = report_page.OUR_WORDS
        try:
            if path == "/link-card":
                out = run_option("link", self.studio, {"backup": d.get("backup"), "name": d.get("name")}) or {"ok": False, "words": W["oc_cant"]}
                if out.get("ok"):
                    self.sync_cards(force=True)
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
        except Exception as ex:
            sys.stderr.write(f"{path}: {ex.__class__.__name__}: {ex}\n")
            out = {"ok": False, "words": W["opt_cant"]}
        return self.answer({k: out[k] for k in ("ok", "words", "again", "busy") if k in out})

    def v35_post(self, path, d):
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
            if not this_computer.no_windows():
                try:
                    import edit_queue
                    base = edit_queue.posting_up()
                    url = f"{base}{report_page.NEXT_CARD_AT}" if base else None
                except (Exception, SystemExit) as ex:
                    sys.stderr.write(f"next-card: {ex.__class__.__name__}: {ex}\n")
            sys.stderr.write(f"next-card asked: {kind} -> {'ok' if url else 'no page'}\n")
            return self.answer({"ok": bool(url), "url": url, "words": "" if url else report_page.OUR_V35["next_cant"]})
        except Exception as ex:
            sys.stderr.write(f"{path}: {ex.__class__.__name__}: {ex}\n")
            return self.answer({"ok": False, "words": first_look.OUR_V35["one_cant"]})

    def known_shoot(self, sid):
        try:
            from where import locate
            _, records = locate(self.studio)
            return any(s.get("id") == sid and s.get("folder") for s in json.loads((records / "shoots.json").read_text(encoding="utf-8"))["shoots"])
        except (Exception, SystemExit):
            return False

    def open_shoot(self, parts):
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
                    pass
                elif not root.is_dir():
                    words = first_look.WORDS["unplugged"].format(drive=this_computer.drive_words(root) or "another drive")
                elif not target.is_dir():
                    words = first_look.WORDS["moved"].format(files_app=this_computer.FILES_APP)
                elif last is not None and now - last <= 1.0:
                    ok, words = True, f"Opened {target.name} in {this_computer.FILES_APP}."
                else:
                    ok, why = show_in_finder(target)
                    APP = this_computer.FILES_APP
                    words = (f"Opened {target.name} in {APP}, behind this window. Click {APP} in {this_computer.APP_BAR} to see it." if why == "behind"
                             else f"Opened {target.name} in {APP}.") if ok else f"Couldn't open {APP}. ({why})"
                    self.last_open[str(target)] = now
        except Exception as e:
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
                if folders:
                    target = root / (folders.pop() if len(folders) == 1 else Path(Path(mine[0]).parts[0]))
            if target is not None:
                there = target.is_file() if parts.path == "/play" else target.is_dir()
                now = time.monotonic()
                last = self.last_open.get(str(target))
                if not there:
                    words = f"That {'video clip' if parts.path == '/play' else 'folder'} isn't there right now. Is {this_computer.drive_words(target) or 'the drive'} plugged in?"
                elif last is not None and now - last <= 1.0:
                    ok, words = True, ""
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
        except Exception as e:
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
        if not self.ours():
            return
        self.context()
        path = urlsplit(self.path).path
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
            if not brand.EDITING_QUEUE:
                arrange._drain(self)
                return self.answer({"ok": False, "words": QUEUE_WORDS}, HTTPStatus.GONE)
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
                    entry, new, _ = edit_queue.add_night_shoot(self.directory, shoot, due)
                else:
                    q = edit_queue.load()
                    entry, new = edit_queue.add_from_night(q, self.directory, shoot, due)
                    edit_queue.save(q)
                    edit_queue.write_page(q)
                words = f"Added to your queue: {entry['name']}, {edit_queue.due_words(entry['due'])}."
                out = {"ok": True, "due": entry["due"], "words": words}
            except (SystemExit, OSError) as ex:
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
        try:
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

    def log_message(self, fmt, *args):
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
    Handler.sync_cards(force=True)
    srv = None
    for port in range(a.port, a.port + 20):
        try:
            srv = fresh.Server(("127.0.0.1", port), partial(Handler, directory=str(studio)))
            break
        except OSError:
            continue
    if not srv:
        sys.exit(f"STOP: no free port between {a.port} and {a.port + 19}.")
    try:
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
