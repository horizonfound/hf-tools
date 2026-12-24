#!/usr/bin/env python3
"""Name your shoots: the page after a backup (name_shoots.py; Nicole's v31 section 6, screenshots 09 and 10; her
answers of Nov 23), and the report's way in to it.

    python3 tests/name_shoots_check.py                                             the routes, the job, the report
    python3 tests/guard.py 3000 python3 tests/name_shoots_check.py --chrome        also the page itself in a hidden Chrome

What it holds: the page and its data by a backup's NAME (never a path, in or out); her words whole, with the three
that are no longer true replaced and named; each shoot's three pictures, when, how many and its name; the
"safe to format" line only when the backup's own records say so; every POST through the same-page-only guard and
checked field by field; two shoots that would share a folder, and a folder name already taken, refused in plain
words before anything is renamed; Save the names as ONE background job that outlives the page server, one shoot
at a time, its record true after a restart, and a job whose process died said to have stopped, never "working"
for ever; mini sessions joined through join_shoots.py; the report's "Put these shoots in one folder".

Everything is pretend: a scratch STUDIO_HOME, pretend drives and cards, whole pretend backups made by night.py, a
page server on a scratch port with STUDIO_NO_WINDOWS_FOR_TESTS. Nothing of the real ~/.studio, no /Volumes.
"""
import http.client
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# Nothing here may ever look at the real ~/.studio: even the modules this test imports itself get a scratch home
# (every script it runs gets its own pretend world's on top of this).
os.environ["STUDIO_HOME"] = tempfile.mkdtemp(prefix="scratch-studio-home-")
os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
import report_options_check as r  # noqa: E402
t = r.t
sys.path.insert(0, str(t.SCRIPTS))

FAILED = []
N = [0]
HERS = HERE.parent.parent / "hf-tools" / "reference-private" / "nicole-handoff-v31-2026-11-22" / "The Assistant - handoff v31"


def check(what, ok, detail=""):
    N[0] += 1
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok or not detail else f"\n        {str(detail)[-900:]}"), flush=True)
    if not ok:
        FAILED.append(what)


def jread(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


class Server:
    def __init__(self, w, **extra):
        self.w, self.proc, self.port, self.extra = w, None, None, extra     # extra: more environment for the server and its jobs

    def start(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port0 = s.getsockname()[1]
        f = self.w["home"] / "posting-url.txt"
        if f.exists():
            f.unlink()
        kw = {"creationflags": 0x00000200} if os.name == "nt" else {"start_new_session": True}
        self.proc = subprocess.Popen([sys.executable, str(t.SCRIPTS / "posting_queue.py"), "serve", "--port", str(port0)],
                                     env=t.child_env(dict(self.w["env"], **self.extra)), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
        end = time.time() + 40
        while time.time() < end and not (f.exists() and f.read_text(encoding="utf-8").strip()):
            time.sleep(0.1)
        self.port = int(re.search(r":(\d+)/", f.read_text(encoding="utf-8")).group(1))
        end = time.time() + 40
        while time.time() < end:
            try:
                if self.http("GET", "/name-shoots.html?backup=x")[0] in (200, 404):
                    return
            except OSError:
                time.sleep(0.1)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def http(self, method, path, body=None, headers=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            h = dict(headers or {})
            data = raw if raw is not None else (json.dumps(body).encode("utf-8") if body is not None else None)
            if data is not None:
                h.setdefault("Content-Type", "application/json")
            c.request(method, path, body=data, headers=h)
            x = c.getresponse()
            return x.status, x.read()
        finally:
            c.close()

    def json(self, method, path, body=None, **kw):
        code, raw = self.http(method, path, body, **kw)
        try:
            return code, json.loads(raw.decode("utf-8"))
        except ValueError:
            return code, {"not json": raw[:200].decode("utf-8", "replace")}

    def url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"


def no_path(w, text):
    text = text if isinstance(text, str) else json.dumps(text)
    return (str(w["base"]) not in text and str(Path(w["base"]).resolve()) not in text and "/Volumes" not in text
            and str(Path(tempfile.gettempdir())) not in text and "\\\\" not in text)


def wait_job(s, q, limit=120):
    end = time.time() + limit
    d = {}
    while time.time() < end:
        code, d = s.json("GET", "/name-shoots-data" + q)
        if d.get("again"):          # its list could not be read for a moment: the page asks again, and so does this
            time.sleep(0.2)
            continue
        if (d.get("job") or {}).get("state") != "working":
            return d
        time.sleep(0.2)
    return d


def save(s, name, names, mini=False, mini_name="", **kw):
    return s.json("POST", "/name-shoots-save", {"backup": name, "names": names, "mini": mini, "mini_name": mini_name}, **kw)


def world(work, name, groups=(5, 4, 3), shoots=("Shoot 1", "Shoot 2", "Shoot 3")):
    w = r.new_world(work, name)
    w["drive"] = r.new_drive(w, "G PAPA", 2000)
    (w["drive"] / "CLIENT WORK").mkdir()
    t.run("studio_file.py", "set", "--drive", w["drive"] / "CLIENT WORK", "--offered", "1", "--file-names", "shoot", env=w["env"])
    b = r.a_backup(w, "CARD", "first card", r.DAY1, groups, list(shoots), w["drive"] / "CLIENT WORK")
    return w, b


# ---------------------------------------------------------------- the cases

def the_words():
    print("Her words, whole")
    import name_shoots
    W, O = name_shoots.WORDS, name_shoots.OUR_WORDS
    page = name_shoots.page_html("a backup")
    for k in ("found", "mini", "placeholder", "mini_placeholder", "mini_default", "save", "later", "another", "another_note", "see_all"):
        check(f"the page carries her line: {W[k][:60]}", json.dumps(W[k], ensure_ascii=False)[1:-1] in page, k)
    text = " ".join(list(W.values()) + list(O.values()))
    check("never 'client name', 'your assistant' or 'Claude' in any line; no example name like Smith",
          "client" not in text.lower() and "your assistant" not in text.lower() and "Claude" not in text and "Smith" not in text)
    check("no em dash, no 'she' or 'he' in our words", "—" not in text and " she " not in f" {text.lower()} " and " he " not in f" {text.lower()} ")
    check("no web font and nothing loaded from the internet", "http://" not in page and "https://" not in page and "@import" not in page)
    check("the three lines of hers that are no longer true are named, each with its reason, and are not on the page for someone whose photos take the shoot's name",
          len(name_shoots.HERS_NOT_TRUE) == 3 and "in your editing queue" not in page)
    mock = HERS / "pages" / "idea-naming-after-the-backup.html"
    if mock.is_file():
        hers = mock.read_text(encoding="utf-8")
        hers_all = hers + (HERS / "UPDATE-v31.md").read_text(encoding="utf-8")
        for k in ("mini", "placeholder", "mini_placeholder", "save", "later", "keep_names", "another", "another_note", "see_all"):
            check(f"her own file has this line word for word: {W[k][:50]}", W[k] in hers, k)
        check("her safe line, her found line and her mini lines match her file but for the names filled in",
              "Every photo is checked and safe on " in hers and "It's safe to format your card." in hers
              and "shoots on your card, sorted by when you took them. Give each one a name, or do it later." in hers
              and "photos, together" in hers and "'Mini sessions'" in hers and "Folder: " in hers)
        check("each line of hers we do not use is in her file", all(k in hers_all for k in name_shoots.HERS_NOT_TRUE))
    else:
        print("  SKIP  her own file is not on this computer (the comparison runs where her handoff is)")


def the_instructions():
    print("The Assistant's instructions")
    skill = HERE.parent / "plugins" / "the-engine" / "skills" / "studio-manager"
    part = (skill / "parts" / "after-the-report.md").read_text(encoding="utf-8")
    core = (skill / "SKILL.md").read_text(encoding="utf-8")
    at = part.find("## Naming the shoots after the backup, and putting shoots in one folder")
    sec = part[at:part.find("\n## ", at + 5)] if at >= 0 else ""
    check("after-the-report.md has the section on naming after the backup and joining", bool(sec))
    for words in ("name_shoots.py url", "join_shoots.py \"<the backup's folder>\" --list", "--shoots s1 s2", "--all --name \"Mini sessions\"",
                  "--dry-run", "--finish", "join the two beach shoots", "never \"client name\"", "Exit 2 is a refusal", "Exit 1 is a stop part way",
                  "never move or rename anything by hand", "Shoots from two different backups can't be joined yet",
                  "Taking a joined shoot apart again is not built", "Take it out of your queue first"):
        check(f"it says: {words[:60]}", words in sec, words)
    # (v35: naming a shoot names its folder for everyone, so the page's "your photos keep their own names" is true for all)
    check("it says naming a shoot names its folder and the photos keep their names, with File names for the files",
          "Naming a shoot names its FOLDER" in sec and "Only the folders get these names. Your photos keep their own names." in sec and "File names on the report" in sec)
    check("no 'your assistant', no 'Claude', no em dash in the section", "your assistant" not in sec.lower() and "Claude" not in sec and "—" not in sec)
    row = next((ln for ln in core.splitlines() if "join the two beach shoots" in ln), "")
    check("the core's table sends naming and joining to that section",
          "parts/after-the-report.md" in row and "name my shoots" in row and "mini sessions" in row
          and "the home page's Name them" not in row, row)      # (her v35: the home card's link is the report; nothing says Name them)
    desc = core.split("---")[1] if core.startswith("---") else ""
    check("the core's description was not touched (still under its limit)", 0 < len(desc) < 1200 and "join" not in desc.lower())


def the_routes(work):
    print("The page and what it draws from")
    w, b = world(work, "routes")
    if not b:
        return
    st = b["records"]
    name = b["session"]
    q = "?backup=" + quote(name)
    s = Server(w)
    s.start()
    try:
        code, raw = s.http("GET", "/name-shoots.html" + q)
        page = raw.decode("utf-8")
        check("the page opens for a backup by its name", code == 200 and "Name your <em>shoots</em>" in page and json.dumps(name) in page)
        check("the page itself holds no path", str(w["base"]) not in page and str(Path(w["base"]).resolve()) not in page and "/Volumes" not in page)
        code, raw = s.http("GET", "/name-shoots.html?backup=no%20such%20backup")
        check("a backup it does not know: 404, with a plain line, not an error page", code == 404 and "I can&#x27;t find that backup." in raw.decode("utf-8"), raw[:300])
        for bad in ("../" + name, str(st), "/etc", ".."):
            code, d = s.json("GET", "/name-shoots-data?backup=" + quote(bad, safe=""))
            check(f"a path where a name belongs finds nothing ({bad[:12]}...)", code == 404 and d.get("ok") is False and no_path(w, d), d)
        code, d = s.json("GET", "/name-shoots-data" + q)
        check("the data: three shoots by id, in shooting order", code == 200 and d.get("ok") and [x["id"] for x in d["shoots"]] == ["s1", "s2", "s3"], d)
        check("the data holds no path anywhere", no_path(w, d))
        check("her safe line, with the drive and the folder on it, because every file's copy is checked",
              d.get("safe") is True and d.get("safe_line") == "✓ Every photo is checked and safe on G PAPA › CLIENT WORK. It's safe to format your card.", d.get("safe_line"))
        s1 = d["shoots"][0]
        check("each shoot: when it was taken in her shape, how many, its folder now, three pictures",
              s1["when"] == "Thursday 9:00 to 9:03 am" and s1["count"] == "5 photos" and s1["folder"] == "Shoot 1_06-04-26" and s1["pics"] == 3, s1)
        check("a name nobody gave is not shown as theirs: the box starts empty", all(x["named"] == "" for x in d["shoots"]), d["shoots"])
        check("the folder pattern carries the photos' own date with dashes, and a mark where the name goes",
              s1["tpl"] == d["mark"] + "_06-04-26" and d["mini_tpl"] == d["mark"] + "_06-04-26", s1["tpl"])
        check("her 'All N photos, together' for mini sessions counts every shoot", d["mini_all"] == "All 12 photos, together", d["mini_all"])
        check("the note under the buttons is true (v35): only the folders get these names, the photos keep their own",
              d["note"] == "Only the folders get these names. Your photos keep their own names.", d["note"])
        code, raw = s.http("GET", "/name-shoots-pic" + q + "&shoot=s2&i=1")
        check("a picture is asked for by the shoot's id and 0, 1 or 2, and is a JPEG", code == 200 and raw[:2] == b"\xff\xd8", raw[:10])
        for bad in ("&shoot=s2&i=3", "&shoot=s9&i=0", "&shoot=s2&i=../manifest.json", "&shoot=s2"):
            check(f"anything else is not found ({bad})", s.http("GET", "/name-shoots-pic" + q + bad)[0] == 404)
        code, d2 = s.json("GET", "/name-shoots-data" + q, headers={"Sec-Fetch-Site": "cross-site"})
        check("another website's page gets nothing from the data", code == 403 and d2 == {"ok": False}, d2)
        check("nor a picture", s.http("GET", "/name-shoots-pic" + q + "&shoot=s1&i=0", headers={"Sec-Fetch-Site": "cross-site"})[0] == 403)
        code, d2 = s.json("GET", "/name-shoots-data" + q, headers={"Host": "evil.example:80"})
        check("nor a request sent under another name", code in (403, 400) and "shoots" not in d2, d2)

        print("Save the names: what is refused")
        before = sorted(os.listdir(w["drive"] / "CLIENT WORK"))

        def refused(what, body, code_want, words=None, **kw):
            code, d = s.json("POST", "/name-shoots-save", body, **kw)
            check(f"{what}: refused ({code_want})" + (", in plain words" if words else ""),
                  (code in code_want if isinstance(code_want, tuple) else code == code_want) and d.get("ok") is False and (not words or words in d.get("words", "")) and no_path(w, d)
                  and sorted(os.listdir(w["drive"] / "CLIENT WORK")) == before and not list((w["home"] / "name-shoots").glob("*.json")), d)
        ok_body = {"backup": name, "names": {"s1": "Aurora"}, "mini": False, "mini_name": ""}
        refused("from another website (Origin)", ok_body, 403, headers={"Origin": "https://evil.example"})
        refused("from another website (Sec-Fetch-Site)", ok_body, 403, headers={"Sec-Fetch-Site": "cross-site"})
        refused("not JSON by type", ok_body, (400, 403, 415), headers={"Content-Type": "text/plain"})
        refused("a field too many", dict(ok_body, path="/tmp"), 400)
        refused("a field missing", {"backup": name, "names": {}}, 400)
        refused("a shoot that is not this backup's", dict(ok_body, names={"s9": "X"}), 400)
        refused("a name that is not text", dict(ok_body, names={"s1": 5}), 400)
        refused("a name far too long", dict(ok_body, names={"s1": "x" * 500}), 400)
        refused("a backup it does not know", dict(ok_body, backup="nope"), 404, "I can't find that backup.")
        refused("a path for a backup", dict(ok_body, backup=str(st)), 404)
        refused("two shoots given one name", dict(ok_body, names={"s1": "Aurora", "s2": "aurora"}), 200, "they would share a folder")
        refused("a name another shoot of this backup already has", dict(ok_body, names={"s1": "Shoot 2"}), 200, "Two shoots can't both be called Shoot 2")
        (w["drive"] / "CLIENT WORK" / "Katie_06-04-26").mkdir()
        before = sorted(os.listdir(w["drive"] / "CLIENT WORK"))
        refused("a folder of that name already there, from some other day's work", dict(ok_body, names={"s3": "katie"}), 200,
                "There is already a folder called Katie_06-04-26 next to these. Give katie another name.")
        os.rmdir(w["drive"] / "CLIENT WORK" / "Katie_06-04-26")

        print("Save the names: one job, one shoot at a time")
        code, d = save(s, name, {"s1": "  The   Aurora Family ", "s3": "Katie", "s2": "   "})
        check("the save is taken and answered at once", code == 200 and d == {"ok": True, "state": "working"}, d)
        code, d2 = save(s, name, {"s2": "Hannah"})
        d = wait_job(s, q, 300)       # GitHub's Windows machine once took over 120 s here (Dec 1)
        job = d.get("job") or {}
        check("it finishes, two of two (the empty box is left alone)", job.get("state") == "done" and job.get("done") == 2 and job.get("total") == 2, (job, d))
        check("a second press while it works is told to wait, or is taken once the first is done; never two at once",
              d2.get("words") == "I'm still working on some shoots' files. Give it a moment." or d2.get("ok") is True, d2)      # v26 drive safety (N10)
        if d2.get("ok"):
            d = wait_job(s, q)
            t.run("rename_shoot.py", st, "--shoot", "s2", "--name", "Shoot 2", env=w["env"])
            code, d = s.json("GET", "/name-shoots-data" + q)
        folders = [x["folder"] for x in d.get("shoots") or []]
        check("the folders have their names, spaces tidied, the date kept", folders == ["The Aurora Family_06-04-26", "Shoot 2_06-04-26", "Katie_06-04-26"], (folders, d))
        got = sorted(os.listdir(w["drive"] / "CLIENT WORK" / "The Aurora Family_06-04-26"))
        check("and the photos keep the names they had (v35: naming a shoot names its folder)",
              got == [f"Shoot_{n:04d}_IMG_{4470 + n}.JPG" for n in range(1, 6)], got)
        bad, n = t.photos_match(w["drive"] / "CLIENT WORK", jread(st / "index.json"), b["card"])
        check(f"every photo is still the card's, byte for byte ({n}), and the card is as it was", not bad and n == 12 and t.card_snapshot(b["card"]) == b["before"], bad)
        check("the names they gave now show in their boxes; the one they left does not",
              [x["named"] for x in d["shoots"]] == ["The Aurora Family", "", "Katie"], [x["named"] for x in d["shoots"]])
        rec = jread(next((w["home"] / "name-shoots").glob("*.json")))
        check("the job's record is kept by the Assistant (not in the backup's records), whole, with what was asked",
              rec.get("state") == "done" and rec.get("finished") and rec.get("ask", {}).get("names") == {"s1": "The Aurora Family", "s3": "Katie"}, rec)
        check("the report was built again with the new names", "The Aurora Family" in (st / "report.html").read_text(encoding="utf-8"))
        s.stop()
        s.start()
        code, d = s.json("GET", "/name-shoots-data" + q)
        check("after the page server starts again the page still knows the names were saved", (d.get("job") or {}).get("state") == "done", d.get("job"))

        print("A job that outlives the page server, and one whose process died")
        code, d = save(s, name, {"s2": "Hannah"})
        s.stop()                                   # the page and its server go away while the job works
        end = time.time() + 60
        f = next((w["home"] / "name-shoots").glob("*.json"))
        while time.time() < end and (jread(f) or {}).get("state") == "working":
            time.sleep(0.2)
        check("the job carried on with no page server and finished", (jread(f) or {}).get("state") == "done"
              and (w["drive"] / "CLIENT WORK" / "Hannah_06-04-26").is_dir(), jread(f))
        s.start()
        dead = subprocess.Popen([sys.executable, "-c", "pass"])
        dead.wait()
        rec = dict(jread(f), state="working", pid=dead.pid, started="2026-11-01T10:00:00", finished=None)
        f.write_text(json.dumps(rec), encoding="utf-8")
        code, d = s.json("GET", "/name-shoots-data" + q)
        job = d.get("job") or {}
        check("a job whose process is gone is said to have stopped, with what to do, never 'working' for ever",
              job.get("state") == "stopped" and job.get("line") == "This stopped before it was done. Nothing is lost. Press Save the names to try again.", job)
        # after a power cut and a restart, the dead job's number belongs to some other program that is alive
        f.write_text(json.dumps(dict(rec, pid=os.getppid() if os.name != "nt" else os.getpid())), encoding="utf-8")
        code, d = s.json("GET", "/name-shoots-data" + q)
        check("so is one whose number now belongs to another, living program: told by the job's own lock, never by its number",
              (d.get("job") or {}).get("state") == "stopped", d.get("job"))
        code, out = t.run("name_shoots.py", "status", st, env=w["env"])
        check("and the chat's status says the same", '"state": "stopped"' in out, out)
        rec = dict(rec, pid=None)
        f.write_text(json.dumps(rec), encoding="utf-8")
        code, d = s.json("GET", "/name-shoots-data" + q)
        check("so is one that never came up at all", (d.get("job") or {}).get("state") == "stopped", d.get("job"))
        code, d = save(s, name, {"s2": "Hannah"})
        d = wait_job(s, q)
        check("pressing Save again is taken and ends done", (d.get("job") or {}).get("state") == "done", d.get("job"))

        print("These are mini sessions. Keep them in one folder.")
        code, d = save(s, name, {}, mini=True, mini_name="")
        d = wait_job(s, q)
        check("the three shoots are one, in her default name's folder", (d.get("job") or {}).get("state") == "done"
              and [x["folder"] for x in d["shoots"]] == ["Mini sessions_06-04-26"], d)
        got = sorted(x for x in os.listdir(w["drive"] / "CLIENT WORK") if not x.startswith("."))
        inside = sorted(os.listdir(w["drive"] / "CLIENT WORK" / "Mini sessions_06-04-26")) if got == ["Mini sessions_06-04-26"] else []
        check("on the drive: one folder, the photos numbered on across all three in shooting order",
              inside == [f"Mini_{n:04d}_IMG_{4470 + n}.JPG" for n in range(1, 13)], str(got) + str(inside))
        bad, n = t.photos_match(w["drive"] / "CLIENT WORK", jread(st / "index.json"), b["card"])
        check(f"every photo is still the card's, byte for byte ({n})", not bad and n == 12, bad)
        code, d = save(s, name, {}, mini=True, mini_name="Again")
        check("mini sessions with one shoot left has nothing to put together, and says so",
              d.get("ok") is False and d.get("words") == "There is only one shoot here, so there is nothing to put together.", d)

        print("The safe line only when the records say so")
        m = jread(st / "manifest.json")
        keep = json.dumps(m)
        m["sample"] = {"kept": 3, "of": 12}
        (st / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
        code, d = s.json("GET", "/name-shoots-data" + q)
        check("a sample is never called safe to format", d.get("safe") is False and "safe to format" not in d.get("safe_line", "") and "Keep your card" in d.get("safe_line", ""), d.get("safe_line"))
        m.pop("sample")
        m["problems"] = ["pretend"]
        time.sleep(0.02)
        (st / "manifest.json").write_text(json.dumps(m) + " ", encoding="utf-8")
        code, d = s.json("GET", "/name-shoots-data" + q)
        check("nor a backup with a problem on record", d.get("safe") is False and "safe to format" not in d.get("safe_line", "").replace("before you format", ""), d.get("safe_line"))
        (st / "manifest.json").write_text(keep, encoding="utf-8")
    finally:
        s.stop()
    return w, b


def cut_off_and_stuck(work):
    import name_shoots
    HALF = "This was cut off part way. Nothing is lost. Press Finish it and it will carry on."
    LOOK = "This stopped on something I can't sort out from this page. Nothing is lost. Tell the Assistant and it will take a look."
    check("a line that names a file of ours never reaches the page", name_shoots.plain("STOP: no shoot s2 in shoots.json.", "fallback") == "fallback"
          and name_shoots.plain("STOP: a folder named Katie_06-04-26 already exists. Nothing renamed.", "x").startswith("a folder named Katie"))

    def queue_of(w, st):
        return sorted(x["shoot"] for x in (jread(w["home"] / "queue.json", {}) or {}).get("shoots", [])
                      if Path(x.get("studio", "")).resolve() == Path(st).resolve())

    print("A mini-sessions join cut off right after its records were written")
    w, b = world(work, "cut-after")
    if b:
        st, name = b["records"], b["session"]
        q = "?backup=" + quote(name)
        s = Server(w, STUDIO_JOIN_CUT_FOR_TESTS="after-records")
        s.start()
        try:
            code, d = save(s, name, {}, mini=True, mini_name="Minis")
            d = wait_job(s, q)
            job = d.get("job") or {}
            check("the job is said to have been cut off, with the one thing to press", job.get("state") == "stopped" and job.get("line") == HALF and d.get("half") is True and d.get("stuck") is False, d)
            s.stop()
            s = Server(w)
            s.start()
            code, d = s.json("GET", "/name-shoots-data" + q)
            check("after the server starts again the page still knows it is half done", d.get("half") is True and (d.get("job") or {}).get("line") == HALF, d.get("job"))
            code, d = save(s, name, {})                    # what Finish it sends: no names, no tick
            check("Finish it is taken as a job, never answered 'done' with nothing run", code == 200 and d == {"ok": True, "state": "working"}, d)
            d = wait_job(s, q)
            e = (jread(st / "join-log.json", {}).get("joins") or [{}])[0]
            check("the job ends done, and the join really is finished in its log", (d.get("job") or {}).get("state") == "done" and e.get("finished") and not e.get("problems")
                  and d.get("half") is False, {k: v for k, v in e.items() if k != "moves"})
            check("the editing queue's list (what Your backups draws from) has the one joined shoot", queue_of(w, st) == ["s1"], queue_of(w, st))
            rep_ = (st / "report.html").read_text(encoding="utf-8")
            check("the report was built again with the joined shoot", "Minis" in rep_ and "Shoot 2" not in rep_)
            check("on the drive: the one folder", sorted(x for x in os.listdir(w["drive"] / "CLIENT WORK") if not x.startswith(".")) == ["Minis_06-04-26"])
        finally:
            s.stop()

    print("A mini-sessions join cut off before its records were written, then names sent by a page a step behind")
    w, b = world(work, "cut-before")
    if b:
        st, name = b["records"], b["session"]
        q = "?backup=" + quote(name)
        s = Server(w, STUDIO_JOIN_CUT_FOR_TESTS="moves:3")
        s.start()
        try:
            save(s, name, {}, mini=True, mini_name="Minis")
            d = wait_job(s, q)
            check("cut off part way: half done, nothing else offered", d.get("half") is True and (d.get("job") or {}).get("state") == "stopped", d.get("job"))
            s.stop()
            s = Server(w)
            s.start()
            code, d = save(s, name, {"s1": "Fam0", "s2": "Fam1", "s3": "Fam2"})
            d = wait_job(s, q)
            job = d.get("job") or {}
            check("names sent while a join is half done only finish the join: no name is given, no line of ours about a file",
                  job.get("state") == "done" and job.get("finish") is True and [x["folder"] for x in d["shoots"]] == ["Minis_06-04-26"]
                  and "shoots.json" not in json.dumps(d), d)
            bad, n = t.photos_match(w["drive"] / "CLIENT WORK", jread(st / "index.json"), b["card"])
            check(f"every photo is still the card's, byte for byte ({n})", not bad and n == 12, bad)
        finally:
            s.stop()

    print("A Save pressed while the job before it is winding up")
    w, b = world(work, "winding-up")
    if b:
        st, name = b["records"], b["session"]
        q = "?backup=" + quote(name)
        s = Server(w, STUDIO_NAME_JOB_HOLD_FOR_TESTS="before-last-write:4")
        s.start()
        try:
            save(s, name, {"s1": "Shoot 2", "s2": "Zed"})            # the renamer refuses the first: that folder is there
            time.sleep(2.0)
            code, d = s.json("GET", "/name-shoots-data" + q)
            check("until the job has done its last thing the page says it is working, never its outcome early", (d.get("job") or {}).get("state") == "working", d.get("job"))
            code, d2 = save(s, name, {"s3": "Katie"})
            check("a Save pressed meanwhile is told to wait, never taken and then lost",
                  d2.get("ok") is False and d2.get("words") == "I'm still working on some shoots' files. Give it a moment.", d2)      # v26 drive safety (N10)
            d = wait_job(s, q)
            job = d.get("job") or {}
            check("then the outcome, in plain words", job.get("state") == "problem" and "already exists" in job.get("line", "") and job.get("line", "").endswith("Nothing is lost."), job)
            s.stop()
            s = Server(w)
            s.start()
            # (a slow PC may still be letting go of the job before: the page is told to wait, and a Save is pressed again;
            #  and the job before's outcome stays up until this one is under way, so wait for this one's own end)
            end = time.time() + 60
            while True:
                code, d2 = save(s, name, {"s3": "Katie"})
                if d2.get("ok") is not False or time.time() > end:
                    break
                time.sleep(0.5)
            end = time.time() + 120
            while True:
                d = wait_job(s, q)
                if (d.get("job") or {}).get("state") == "done" or time.time() > end:
                    break
                time.sleep(0.5)
            check("and the next Save is taken and done", d2.get("ok") is True and (d.get("job") or {}).get("state") == "done"
                  and (w["drive"] / "CLIENT WORK" / "Katie_06-04-26").is_dir(), d.get("job"))
        finally:
            s.stop()

    print("A rename that can't be finished by pressing again")
    w, b = world(work, "stuck")
    if b:
        st, name = b["records"], b["session"]
        q = "?backup=" + quote(name)
        gone = w["drive"] / "CLIENT WORK" / "Shoot 3_06-04-26" / "Shoot_0002_IMG_4481.JPG"
        check("a photo of the third shoot is there to be moved out by hand", gone.is_file(), sorted(os.listdir(gone.parent)))
        away = w["drive"] / "stray.JPG"
        os.rename(gone, away)
        s = Server(w)
        s.start()
        try:
            # a photo they moved out of a shoot's folder (culling) never stops a rename (version 10's last review:
            # it stopped the rename part way, and then every rename and join of the backup for good)
            save(s, name, {"s1": "Aurora", "s3": "Katie"})
            d = wait_job(s, q)
            job = d.get("job") or {}
            check("a photo moved out of a shoot's folder by hand does not stop Save the names: both shoots are renamed",
                  job.get("state") == "done" and d.get("half") is False and d.get("stuck") is False
                  and [x["folder"] for x in d["shoots"]] == ["Aurora_06-04-26", "Shoot 2_06-04-26", "Katie_06-04-26"], d.get("job"))
            # a rename cut off with something of theirs in the way of a photo's new name: pressing again can't
            # finish that (the state is laid out by hand, as a kill at that moment would leave it)
            cw = w["drive"] / "CLIENT WORK"
            files = sorted((cw / "Shoot 2_06-04-26").glob("*.JPG"))
            orig = {p["file"]: p["original"] for p in jread(Path(st) / "index.json")["photos"]}
            moves = [{"from": f"Shoot 2_06-04-26/{f.name}", "to": f"Hannah_06-04-26/{f.name.replace('Shoot_', 'Hannah_', 1)}",
                      "original": orig[f"Shoot 2_06-04-26/{f.name}"], "sha256": hashlib.sha256(f.read_bytes()).hexdigest()} for f in files]
            log = jread(Path(st) / "rename-log.json")
            log["renames"].append({"shoot": "s2", "from_name": "Shoot 2", "to_name": "Hannah", "started": "2026-11-23T10:00:00",
                                   "moves": moves, "verified": 0, "problems": []})
            (Path(st) / "rename-log.json").write_text(json.dumps(log), encoding="utf-8")
            os.rename(cw / "Shoot 2_06-04-26", cw / "Hannah_06-04-26")
            in_way = cw / "Hannah_06-04-26" / Path(moves[0]["to"]).name
            in_way.write_bytes(b"something of theirs with that very name")
            code, d = s.json("GET", "/name-shoots-data" + q)
            check("the cut-off rename is seen, and the page offers Finish it", d.get("half") is True and d.get("stuck") is False, d.get("job"))
            save(s, name, {})
            d = wait_job(s, q)
            job = d.get("job") or {}
            check("when finishing it fails too, the page no longer promises that pressing again will finish it: tell the Assistant",
                  job.get("state") == "stopped" and job.get("line") == LOOK and d.get("stuck") is True and d.get("half") is False, d.get("job"))
            code, d2 = save(s, name, {"s2": "Hannah"})
            check("and another press is answered with the same line, nothing started", d2.get("ok") is False and d2.get("words") == LOOK, d2)
            check("no path and no file name of ours anywhere in what the page gets", no_path(w, d) and ".json" not in json.dumps(d))
            check("what was in the way is still there, untouched", in_way.read_bytes() == b"something of theirs with that very name")
            # what was in the way is moved out; the chat's finish command mends it
            os.rename(in_way, w["drive"] / "theirs.JPG")
            code, out = t.run("join_shoots.py", st, "--finish", env=w["env"])
            code2, d = s.json("GET", "/name-shoots-data" + q)
            check("once the Assistant has finished it from the chat the page is itself again", code == 0 and d.get("stuck") is False and d.get("half") is False
                  and [x["folder"] for x in d["shoots"]] == ["Aurora_06-04-26", "Hannah_06-04-26", "Katie_06-04-26"], out + str(d.get("shoots")))
        finally:
            s.stop()


def read_while_saved(work):
    """ours (v41 fix). On a PC a record can't be opened in the instant another program puts a newer one in its place.
    GitHub's PC (job 150359383610) asked for the page's data while a join was saving shoots.json, and was told
    "This backup has not been sorted into shoots yet": can't read it was taken for "not there", and the page stopped
    asking. Played here by taking read permission away from shoots.json (a Mac never refuses a read mid-save)."""
    print("A list of shoots that can't be read for a moment (a PC, while it is being saved)")
    if os.name == "nt":
        print("  SKIP  played by taking read permission away, which a PC does not honour (there it is the real race)")
        return
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        print("  SKIP  run as the administrator, who can read anything")
        return
    import threading
    import name_shoots as N_
    w, b = world(work, "read-while-saved")
    if not b:
        return
    st, name = b["records"], b["session"]
    q = "?backup=" + quote(name)
    sj = st / "shoots.json"
    mode = sj.stat().st_mode
    s = Server(w)
    s.start()
    try:
        code, d = s.json("GET", "/name-shoots-data" + q)
        check("first, the page's data has its three shoots", code == 200 and len(d.get("shoots") or []) == 3, d.get("words"))
        os.chmod(sj, 0)
        back = threading.Timer(0.25, lambda: os.chmod(sj, mode))
        back.start()
        try:
            code, d = s.json("GET", "/name-shoots-data" + q)
        finally:
            back.join()
            os.chmod(sj, mode)
        check("unreadable for a quarter of a second: asked again, and the page gets its three shoots", code == 200 and len(d.get("shoots") or []) == 3, d)
        os.chmod(sj, 0)
        try:
            code, d = s.json("GET", "/name-shoots-data" + q)
        finally:
            os.chmod(sj, mode)
        check("still unreadable: never 'not sorted into shoots yet', but a moment's wait the page asks again after",
              d.get("again") is True and d.get("words") == N_.OUR_WORDS.get("reading_again", "(no such line)") and "not been sorted" not in json.dumps(d), d)
        check("the page's script asks again on that answer instead of stopping", "j.again" in s.http("GET", "/name-shoots.html" + q)[1].decode("utf-8"))
        code, d = s.json("GET", "/name-shoots-data" + q)
        check("readable again: the three shoots", code == 200 and len(d.get("shoots") or []) == 3, d.get("words"))
    finally:
        os.chmod(sj, mode)
        s.stop()


def read_while_renaming(work):
    """ours (v22 ci6). GitHub's PC (job 153213630753) was told there was no job in the middle of Save the names
    ("both shoots are renamed" failed with no job at all): the job's own record, and the editing queue's list the
    backup is found from, are saved again after every step, and on a PC neither can be opened in that instant.
    The test (like the page) took "no job" for finished and went on while the job was still renaming. Played here
    by taking read permission away for longer than the page server waits (a Mac never refuses a read mid-save)."""
    print("A job's record, or the list a backup is found from, that can't be read for a moment (a PC, mid-rename)")
    if os.name == "nt":
        print("  SKIP  played by taking read permission away, which a PC does not honour (there it is the real race)")
        return
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        print("  SKIP  run as the administrator, who can read anything")
        return
    import name_shoots as N_
    w, b = world(work, "read-while-renaming")
    if not b:
        return
    st, name = b["records"], b["session"]
    q = "?backup=" + quote(name)
    s = Server(w, STUDIO_NAME_JOB_HOLD_FOR_TESTS="before-last-write:30")      # the job stays at work, its lock held
    s.start()
    try:
        save(s, name, {"s1": "Aurora"})
        end = time.time() + 60
        d = {}
        while time.time() < end:
            code, d = s.json("GET", "/name-shoots-data" + q)
            j = d.get("job") or {}
            if j.get("state") == "working" and j.get("done") == 1:
                break
            time.sleep(0.2)
        check("first, the job is at work, its one rename done, holding on before its last write",
              (d.get("job") or {}).get("state") == "working" and (d.get("job") or {}).get("done") == 1, d.get("job"))
        jobs = sorted((w["home"] / "name-shoots").glob("*.json"))
        check("the job's record is the one in the Assistant's own folder", len(jobs) == 1, jobs)
        jf = jobs[0]
        mode = jf.stat().st_mode
        os.chmod(jf, 0)
        try:
            code, d = s.json("GET", "/name-shoots-data" + q)
        finally:
            os.chmod(jf, mode)
        check("its record unreadable: still working, never 'no job' (which the page and the test took for finished)",
              code == 200 and (d.get("job") or {}).get("state") == "working", (code, d.get("job"), d.get("words")))
        # the editing queue's list, saved again by every rename, once the backup is no longer remembered as found
        qf = w["home"] / "queue.json"
        check("the editing queue's list is there (the backup is found from it)", qf.is_file())
        time.sleep(N_.FOUND_FOR + 0.5)
        qmode = qf.stat().st_mode
        os.chmod(qf, 0)
        try:
            code, d = s.json("GET", "/name-shoots-data" + q)
        finally:
            os.chmod(qf, qmode)
        check("the list unreadable a moment: the backup is still found, the job still working, never 'no such backup'",
              code == 200 and (d.get("job") or {}).get("state") == "working" and len(d.get("shoots") or []) == 3, (code, d.get("words")))
    finally:
        s.stop()
    # facts() could not read the shoots' list, and by the time it was looked at again it could: asked again, never
    # "not sorted into shoots yet"
    snippet = r"""
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import name_shoots as N
studio = Path(sys.argv[2])
real, first = N._json, {"n": 0}
def once_unread(p, default=None, unread=None):
    if Path(p).name == "shoots.json" and first["n"] == 0 and unread is None:
        first["n"] += 1
        return default          # as a read that kept failing returns
    return real(p, default, unread)
N._json = once_unread
N.find_backup = lambda name: studio
import arrange
arrange.our_host = lambda handler: True
N._cross_site = lambda handler: False
got = {}
N._answer = lambda handler, obj, code=200: got.update(obj=obj, code=code)
N.handle_get(None, "/name-shoots-data", "backup=x")
print(json.dumps(got))
"""
    r_ = subprocess.run([sys.executable, "-c", snippet, str(t.SCRIPTS), str(st)], env=t.child_env(w["env"]),
                        capture_output=True, text=True, timeout=60)
    try:
        got = json.loads(r_.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        got = {"error": (r_.stdout + r_.stderr)[-700:]}
    obj = got.get("obj") or {}
    check("the shoots' list unreadable in the first look and readable in the second: asked again, never 'not sorted'",
          obj.get("again") is True and "not been sorted" not in json.dumps(obj), got)


def the_report(work):
    print("The report's way in")
    w, b = world(work, "report", groups=(3, 3), shoots=("Beach", "Palms"))
    if not b:
        return
    st = b["records"]
    t.run("report_page.py", st, env=w["env"])
    page = (st / "report.html").read_text(encoding="utf-8")
    # (v35, sections 6 and 7: the report is the one page after a backup. "Put these shoots in one folder", which led
    # to Name your shoots, is off the report; its own "Put them in one folder instead" joins them right there. The
    # route that gave this page's address still answers, for old links.)
    check("a backup with two shoots no longer has the button that led to Name your shoots; the report joins them itself",
          "id='ns-open'" not in page and "Put these shoots in one folder" not in page and "Put them in one folder instead" in page
          and "fetch('join-all'" in page and "fetch('name-shoots-url'" not in page)
    srv, base = r.serve(w, st)
    try:
        code, body = r.get(base, "/name-shoots-url")
        check("the report's server answers for THIS backup; inside a test no page server is started and no path is given",
              code == 503 and json.loads(body) == {"url": None}, body)
        code, body = r.post(base, "/name-shoots-url", {})
        check("it is only ever asked, never posted to", code in (403, 404, 405, 501), code)
    finally:
        srv.terminate()
    import name_shoots
    with t.environ(**w["env"]):
        check("no page address is made inside a test", name_shoots.url_for(st) is None)
    code, out = t.run("join_shoots.py", st, "--all", env=w["env"])
    t.run("report_page.py", st, env=w["env"])
    page = (st / "report.html").read_text(encoding="utf-8")
    check("a backup with one shoot has no such button (there is nothing to put together)", code == 0 and "id='ns-open'" not in page)


def N_WORDS():
    import name_shoots
    return name_shoots.OUR_WORDS


def the_page(work, shot=None):
    print("The page in a hidden Chrome")
    import chrome_drive
    if not chrome_drive.find_chrome():
        print("  SKIP  no Chrome on this computer")
        return
    w, b = world(work, "chrome")
    if not b:
        return
    name = b["session"]
    s = Server(w)
    s.start()
    try:
        with chrome_drive.Chrome(work=str(work / "chrome-profile"), size=(1100, 900)) as c:
            c.open(s.url("/name-shoots.html?backup=" + quote(name)))
            c.wait_for("document.querySelectorAll('.nshoot').length === 3", 15)
            check("her title, with the last word in her accent", c.js("document.getElementById('title').innerHTML") == "Name your <em>shoots</em>")
            check("her safe line, bold, then her found line",
                  c.js("document.getElementById('safe').textContent") == "✓ Every photo is checked and safe on G PAPA › CLIENT WORK. It's safe to format your card."
                  and c.js("document.getElementById('sub').textContent") == "We found 3 shoots on your card, sorted by when you took them. Give each one a name, or do it later.")
            check("her mini sessions box, not ticked", c.js("document.querySelector('.mini').textContent") == "These are mini sessions. Keep them in one folder."
                  and c.js("document.getElementById('mini').checked") is False)
            try:
                c.wait_for("[...document.querySelectorAll('.nshoot img')].every(i => i.complete && i.naturalWidth > 0)", 15)
            except Exception:  # noqa: BLE001  (the check below says what is missing)
                pass
            check("each shoot: three pictures that loaded, when and how many, a box that says Shoot name, the folder it has now",
                  c.js("[...document.querySelectorAll('.nshoot')].every(b => b.querySelectorAll('img').length === 3 && [...b.querySelectorAll('img')].every(i => i.complete && i.naturalWidth > 0))")
                  and c.js("document.querySelector('.nshoot small').textContent") == "Thursday 9:00 to 9:03 am · 5 photos"
                  and c.js("document.getElementById('name-s1').placeholder") == "Shoot name"
                  and c.js("document.querySelector('.nshoot .pv').textContent") == "Folder: Shoot 1_06-04-26")
            check("Save the names and Do it later side by side, the true note under them",
                  c.js("document.getElementById('save').textContent") == "Save the names" and c.js("document.getElementById('later').textContent") == "Do it later"
                  and c.js("document.querySelector('.note').textContent") == "Only the folders get these names. Your photos keep their own names.")
            if os.name != "nt" and not (hasattr(os, "geteuid") and os.geteuid() == 0):
                # ours (v41 fix): its list can't be read for a while (a PC, mid-save, played by taking read permission
                # away): the page says one moment and keeps asking, never "not sorted", and draws the shoots once it can
                sj = b["records"] / "shoots.json"
                mode = sj.stat().st_mode
                os.chmod(sj, 0)
                try:
                    c.reload()
                    try:
                        c.wait_for("document.getElementById('sub').textContent === %s" % json.dumps(N_WORDS().get("reading_again", "(no such line)")), 30)
                    except chrome_drive.Timeout:
                        pass                    # the check below says what the page said instead
                    seen = c.js("document.getElementById('sub').textContent")
                finally:
                    os.chmod(sj, mode)
                try:
                    c.wait_for("document.querySelectorAll('.nshoot').length === 3", 15)
                except chrome_drive.Timeout:
                    pass
                check("the page while its list can't be read: one moment, asked again, then the shoots; never 'not sorted'",
                      "not been sorted" not in seen and c.js("document.querySelectorAll('.nshoot').length") == 3, seen)
            c.click("#name-s1")
            c.type_text("Aurora")
            check("the folder name updates as they type, in their pattern, with the photos' own date",
                  c.js("document.querySelector('.nshoot .pv').textContent") == "Folder: Aurora_06-04-26", c.js("document.querySelector('.nshoot .pv').textContent"))
            c.click("#name-s2")
            c.type_text('<b>Ka"tie</b>')
            check("a name is only ever text on the page, and the folder shows what the drive will take",
                  c.js("document.querySelectorAll('.nshoot b').length") == 0
                  and c.js("document.querySelectorAll('.nshoot .pv')[1].textContent") == "Folder: b Ka tie b_06-04-26", c.js("document.querySelectorAll('.nshoot .pv')[1].textContent"))
            c.js("(() => { const i = document.getElementById('name-s2'); i.value = 'Aurora'; i.dispatchEvent(new Event('input')); })()")
            c.click("#save")
            c.wait_for("document.getElementById('line').textContent.length > 0", 10)
            check("two shoots with one name: told right under the buttons, and the names they typed are still in their boxes",
                  "they would share a folder" in c.js("document.getElementById('line').textContent")
                  and c.js("document.getElementById('name-s1').value") == "Aurora" and c.js("document.getElementById('save').disabled") is False)
            c.js("(() => { const i = document.getElementById('name-s2'); i.value = 'Hannah'; i.dispatchEvent(new Event('input')); })()")
            if shot:
                shutil.copyfile(c.screenshot("name-shoots-form.png"), Path(shot) / "name-shoots-form.png")
            c.click("#save")
            c.wait_for("document.getElementById('named') !== null", 60)
            check("All set: her title, the safe line, the folders as they are on the drive now",
                  c.js("document.getElementById('title').innerHTML") == "All <em>set.</em>"
                  and c.js("[...document.querySelectorAll('#named p')].map(p => p.textContent)") == ["Aurora_06-04-26", "Hannah_06-04-26", "Shoot 3_06-04-26"],
                  c.js("[...document.querySelectorAll('#named p')].map(p => p.textContent)"))
            check("the line under them says Your backups, never the editing queue", c.js("document.querySelector('.dest').textContent") == "Each in its own folder, in Your backups.")
            check("Back up another card with her line beside it, See all my backups, and a way back to the names",
                  c.js("document.getElementById('another').textContent") == "Back up another card"
                  and c.js("document.querySelector('.row small').textContent") == "Got another card from the same day? It goes in with these."
                  and c.js("document.getElementById('seeAll').getAttribute('href')") == "/backups"
                  and c.js("document.getElementById('change').getAttribute('href')").endswith("&again=1"))
            if shot:
                shutil.copyfile(c.screenshot("name-shoots-all-set.png"), Path(shot) / "name-shoots-all-set.png")
            c.reload()
            c.wait_for("document.getElementById('named') !== null", 15)
            check("a reload shows where it stands: still All set", c.js("document.getElementById('title').innerHTML") == "All <em>set.</em>")
            c.open(s.url("/name-shoots.html?backup=" + quote(name) + "&again=1"))
            c.wait_for("document.querySelectorAll('.nshoot').length === 3", 15)
            check("Change the names opens the boxes again, with the names they gave in them",
                  c.js("document.getElementById('name-s1').value") == "Aurora" and c.js("document.getElementById('name-s3').value") == "")
            c.click("#mini")
            c.wait_for("document.getElementById('name-mini') !== null", 5)
            check("mini sessions: one block, one picture from each shoot, her 'All 12 photos, together', her placeholder and her default folder",
                  c.js("document.querySelectorAll('.nshoot').length") == 1 and c.js("document.querySelectorAll('.nshoot img').length") == 3
                  and c.js("document.querySelector('.nshoot small').textContent") == "All 12 photos, together"
                  and c.js("document.getElementById('name-mini').placeholder") == "Name the mini sessions"
                  and c.js("document.querySelector('.nshoot .pv').textContent") == "Folder: Mini sessions_06-04-26")
            c.click("#name-mini")
            c.type_text("Fall minis")
            check("its folder updates as they type too", c.js("document.querySelector('.nshoot .pv').textContent") == "Folder: Fall minis_06-04-26")
            c.click("#save")
            c.wait_for("document.getElementById('named') !== null", 60)
            check("All set shows the one folder, and says In one folder",
                  c.js("[...document.querySelectorAll('#named p')].map(p => p.textContent)") == ["Fall minis_06-04-26"]
                  and c.js("document.querySelector('.dest').textContent") == "In one folder, in Your backups.",
                  c.js("document.querySelector('.dest').textContent"))
            check("nothing on the page scrolls sideways at this width", c.js("document.documentElement.scrollWidth <= window.innerWidth"))
            got = sorted(os.listdir(w["drive"] / "CLIENT WORK" / "Fall minis_06-04-26"))
            check("and on the drive the twelve photos are in it, in order", got == [f"Fall_{n:04d}_IMG_{4470 + n}.JPG" for n in range(1, 13)], got)

            print("The page when a join was cut off")
            w2, b2 = world(work, "chrome-half")
            if b2:
                s.stop()
                s = Server(w2)
                s.start()
                code, out = t.run("join_shoots.py", b2["records"], "--all", "--name", "Minis", env=dict(w2["env"], STUDIO_JOIN_CUT_FOR_TESTS="moves:3"))
                c.open(s.url("/name-shoots.html?backup=" + quote(b2["session"])))
                c.wait_for("document.getElementById('finish') !== null", 15)
                check("only the line and one button, Finish it, right under it: no name boxes, no tick box, no Save",
                      code == 70 and c.js("document.getElementById('line').textContent") == "This was cut off part way. Nothing is lost. Press Finish it and it will carry on."
                      and c.js("document.getElementById('finish').textContent") == "Finish it"
                      and c.js("document.querySelectorAll('.nshoot, #mini, #save').length") == 0, c.js("document.getElementById('top').textContent"))
                c.click("#finish")
                c.wait_for("document.getElementById('named') !== null", 60)
                check("Finish it finishes the join: All set, the one folder",
                      c.js("[...document.querySelectorAll('#named p')].map(p => p.textContent)") == ["Minis_06-04-26"],
                      c.js("document.getElementById('top').textContent"))
                # a join that has stopped on a problem (written by hand here): pressing again is not the answer
                jl = b2["records"] / "join-log.json"
                log = jread(jl)
                log["joins"].append({"ids": ["s8", "s9"], "name": "X", "moves": [], "problems": ["pretend"], "started": "x"})
                jl.write_text(json.dumps(log), encoding="utf-8")
                c.reload()
                c.wait_for("document.getElementById('line') !== null", 15)
                check("stopped on a problem: one line that says to tell the Assistant, and nothing to press",
                      c.js("document.getElementById('line').textContent") == "This stopped on something I can't sort out from this page. Nothing is lost. Tell the Assistant and it will take a look."
                      and c.js("document.querySelectorAll('#finish, #save, .nshoot, #named').length") == 0, c.js("document.getElementById('top').textContent"))
    finally:
        s.stop()
        chrome_drive.stop_all()


JUST_FINISHED = r"""
import json, sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import name_shoots as N
studio = Path(sys.argv[2])
studio.mkdir(parents=True, exist_ok=True)
rec = {"state": "working", "backup": studio.name, "records": str(studio), "ask": {"names": {"s1": "Katie"}, "mini": False, "mini_name": ""},
       "todo": [["s1", "Katie"]], "done": 0, "total": 1, "now": "", "line": "", "started": datetime.now().isoformat(timespec="seconds"),
       "finished": None, "pid": 4242}
N.job_write(studio, rec)
looks = {"n": 0}
def ended_meanwhile(tag):
    # the job finishes between the page server's two looks: its record says done, its lock is free
    looks["n"] += 1
    if sys.argv[3] == "finished":
        N.job_write(studio, dict(rec, state="done", done=1, finished=rec["started"]))
    return False
N.job_running = ended_meanwhile
got = N.job_state(studio) or {}
print(json.dumps({"state": got.get("state"), "line": got.get("line"), "looks": looks["n"]}))
"""


def just_finished(work):
    """A job's record and "is it still running?" are two looks. A job that ended between them was told as cut
    off ("Press Finish it") though it had just finished: GitHub's Mac caught it once (Nov 23). Played here by
    having the job finish exactly between the two looks."""
    print("A job that finishes between the page server's two looks at it")
    env = dict(os.environ, STUDIO_HOME=str(work / "just-finished-home"), PYTHONIOENCODING="utf-8", STUDIO_NO_WINDOWS_FOR_TESTS="1")

    def ask(how):
        r = subprocess.run([sys.executable, "-c", JUST_FINISHED, str(t.SCRIPTS), str(work / "just-finished" / how / "a backup"), how],
                           env=env, capture_output=True, text=True, timeout=60)
        try:
            return json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return {"error": (r.stdout + r.stderr)[-700:]}
    got = ask("finished")
    check("it is told as done, never as cut off with 'Press Finish it'", got.get("state") == "done" and not got.get("line") and got.get("looks", 0) >= 1, got)
    got = ask("died")
    check("a job that really died (its record still says working, its lock free) is still told as stopped, in plain words",
          got.get("state") == "stopped" and bool(got.get("line")), got)


def main():
    chrome = "--chrome" in sys.argv
    shot = sys.argv[sys.argv.index("--shot") + 1] if "--shot" in sys.argv else None
    work = Path(tempfile.mkdtemp(prefix="name-shoots-check-"))
    try:
        the_words()
        the_instructions()
        the_routes(work)
        cut_off_and_stuck(work)
        read_while_saved(work)
        read_while_renaming(work)
        just_finished(work)
        the_report(work)
        if chrome:
            the_page(work, shot)
        else:
            print("The page in a hidden Chrome\n  SKIP  not asked for (--chrome)")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f"\n{N[0] - len(FAILED)} of {N[0]} passed" + (f"; FAILED: {len(FAILED)}" if FAILED else ""))
    for f in FAILED:
        print("  FAILED: " + f)
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
