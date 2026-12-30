#!/usr/bin/env python3
"""The options on a backup's report.

    python3 report_options.py other-backups "<backup>"      the finished backups that could be this shoot's other card
    python3 report_options.py link "<backup>"               {"backup": <index>, "name": "<its name>"} on stdin
    python3 report_options.py naming "<backup>"             the two offered folder names, with this backup's own shoot
    python3 report_options.py set-naming "<backup>"         {"offered": 1|2, "apply": true|false} on stdin
    python3 report_options.py next-drives "<backup>"        the drives the next backup could go on
    python3 report_options.py set-next-drive "<backup>"     {"drive": <index>, "name": "<its name>"} on stdin

Each prints one line of JSON, last.
"""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer
from where import locate, same_place
this_computer.utf8_output()

DAYS_BACK = 30
MOST = 8


def words():
    import report_page
    return report_page.OUR_WORDS


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def plain_name(session):
    session = str(session or "")
    return session.split(" ", 1)[1] if session[:10].count("-") == 2 and " " in session else session


def day_words(iso):
    try:
        return this_computer.strftime(datetime.fromisoformat(str(iso)[:10]), "%b %-d")
    except (ValueError, TypeError):
        return ""


def other_backups(studio):
    import cards
    import second_copy
    import shoot_report
    studio = Path(studio)
    mine = shoot_report.read(studio, heal=False)
    on_report = [str(studio)] + [c["found"] for c in (mine or {}).get("cards", []) if c.get("found")]
    since = (datetime.now() - timedelta(days=DAYS_BACK)).isoformat(timespec="seconds")
    seen, rows = [], []
    sessions = [s for entry in (cards.load().get("cards") or {}).values() for s in (entry.get("sessions") or [])
                if isinstance(s, dict) and s.get("folder")]
    for s in sorted(sessions, key=lambda x: str(x.get("when") or ""), reverse=True):
        when = str(s.get("when") or "")
        if when < since:
            continue
        place = cards.folder_today(s) if hasattr(cards, "folder_today") else s["folder"]
        if not place:
            continue
        try:
            _, rec = locate(place)
        except SystemExit:
            continue
        rec = Path(rec)
        if any(same_place(str(rec), x) for x in on_report + seen):
            continue
        seen.append(str(rec))
        manifest = read_json(rec / "manifest.json", {}) or {}
        if second_copy.whole(manifest) is not None:
            continue
        if mine and shoot_report.read(rec, heal=False):
            continue
        try:
            f = shoot_report.facts(rec)
        except Exception:
            continue
        session = manifest.get("session") or rec.name
        rows.append({"records": str(rec), "name": plain_name(session), "day": day_words(session) or day_words(when),
                     "count": f["words"], "when": when, "started": str(manifest.get("started") or when)})
        if len(rows) >= MOST:
            break
    return rows


def link(studio, ask):
    import shoot_report
    W = words()
    studio = Path(studio)
    try:
        i, name = ask["backup"], ask["name"]
        assert type(i) is int and isinstance(name, str)
    except (KeyError, AssertionError, TypeError):
        return {"ok": False, "words": W["oc_changed"]}
    rows = other_backups(studio)
    if not (0 <= i < len(rows)) or rows[i]["name"] != name:
        return {"ok": False, "again": True, "words": W["oc_changed"]}
    other = rows[i]
    me = read_json(studio / "manifest.json", {}) or {}
    if shoot_report.read(studio, heal=False):
        order = [str(studio), other["records"]]
    elif shoot_report.read(other["records"], heal=False):
        order = [other["records"], str(studio)]
    else:
        order = sorted([str(studio), other["records"]],
                       key=lambda r: other["started"] if r == other["records"] else str(me.get("started") or ""))
    import contextlib
    import io
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = shoot_report.link(order)
    if code != 0:
        sys.stderr.write(said.getvalue())
        return {"ok": False, "words": W["oc_cant"]}
    n = len((shoot_report.read(studio, heal=False) or {}).get("cards", []))
    return {"ok": True, "words": W["oc_done"] if n == 2 else W["oc_done_many"].format(n=n)}


def shoots_of(studio):
    sh = (read_json(Path(studio) / "shoots.json", {}) or {}).get("shoots") or []
    return [(str(s["id"]), " ".join(str(s.get("name") or s.get("suggested") or "").split()))
            for s in sh if isinstance(s, dict) and s.get("id") and s.get("folder") and (s.get("name") or s.get("suggested"))]


def example_shoot(studio):
    studio = Path(studio)
    sh = (read_json(studio / "shoots.json", {}) or {}).get("shoots") or []
    groups = {g.get("id"): g for g in (read_json(studio / "groups.json", {}) or {}).get("groups") or []}
    for s in sh:
        name = " ".join(str(s.get("name") or s.get("suggested") or "").split())
        starts = sorted(str(groups[g].get("start") or "") for g in s.get("groups") or [] if g in groups)
        if name and starts and starts[0]:
            return name, starts[0]
    manifest = read_json(studio / "manifest.json", {}) or {}
    return "Smith Family", str(manifest.get("finished") or manifest.get("started") or datetime.now().isoformat())


def naming(studio):
    import studio_file
    now = studio_file.load().get("naming") or {}
    name, when = example_shoot(studio)
    ways, current = [], 0
    for n, way in enumerate(studio_file.OFFERED, 1):
        try:
            shown = studio_file.render(way, name, when)
        except Exception:
            shown = way["label"]
        ways.append({"n": n, "example": shown})
        if now.get("folder_pattern") == way["folder_pattern"] and now.get("date_format") == way["date_format"]:
            current = n
    return {"current": current, "ways": ways, "shoots": len(shoots_of(studio))}


def set_naming(studio, ask):
    import studio_file
    W = words()
    try:
        n, apply = ask["offered"], ask.get("apply", False)
        assert type(n) is int and 1 <= n <= len(studio_file.OFFERED) and isinstance(apply, bool)
    except (KeyError, AssertionError, TypeError):
        return {"ok": False, "words": W["nm_cant"]}
    if apply and shoots_of(studio):
        try:
            import second_copy
            if second_copy.status(studio).get("state") == "copying":
                return {"ok": False, "words": W["nm_wait"]}
        except Exception:
            pass
    sf = studio_file.load()
    if studio_file.cant_read():
        return {"ok": False, "words": studio_file.CANT_READ}
    now = sf.setdefault("naming", {})
    way = studio_file.OFFERED[n - 1]
    if not (now.get("folder_pattern") == way["folder_pattern"] and now.get("date_format") == way["date_format"]):
        now.update(way)
        now.pop("example", None)
        try:
            studio_file.save(sf)
        except OSError as e:
            return {"ok": False, "words": getattr(e, "words", None) or W["nm_cant"]}
    shown = next((w["example"] for w in naming(studio)["ways"] if w["n"] == n), way["label"])
    todo = shoots_of(studio) if apply else []
    return {"ok": True, "example": shown, "rename": [list(x) for x in todo],
            "words": (W["nm_saved_renaming"] if todo else W["nm_saved"]).format(example=shown)}


def next_drives(studio=None):
    import second_copy
    import studio_file
    now = (studio_file.load().get("drives") or {}).get("session")
    rows = []
    for d in studio_file.drives():
        rows.append({"path": d["path"], "name": str(d["name"]), "free": second_copy.free_words(int(d.get("free_gb") or 0)),
                     "now": bool(now) and studio_file._inside(now, d["path"])})
    here = f"This {this_computer.COMPUTER}"
    rows.append({"path": None, "name": here, "free": "", "now": bool(now) and not any(r["now"] for r in rows)
                 and studio_file.on_internal_disk(now)})
    return rows


def set_next_drive(studio, ask):
    import studio_file
    W = words()
    try:
        i, name = ask["drive"], ask["name"]
        assert type(i) is int and isinstance(name, str)
    except (KeyError, AssertionError, TypeError):
        return {"ok": False, "words": W["nd_changed"]}
    rows = next_drives(studio)
    if not (0 <= i < len(rows)) or rows[i]["name"] != name:
        return {"ok": False, "again": True, "words": W["nd_changed"]}
    row = rows[i]
    if studio_file.cant_read():
        return {"ok": False, "words": studio_file.CANT_READ}
    try:
        got = studio_file.use_next(computer=True) if row["path"] is None else studio_file.use_next(drive=row["path"])
    except OSError as e:
        return {"ok": False, "words": getattr(e, "words", None) or W["opt_cant"]}
    drive = row["name"] if row["path"] else f"this {this_computer.COMPUTER}"
    if row["path"] and str(got.get("where") or "").startswith("in "):
        drive += f", {got['where']}"
    if got["state"] == "stop" and got.get("cannot"):
        return {"ok": False, "words": got["why"]}
    if got["state"] == "saved":
        return {"ok": True, "words": W["nd_saved"].format(drive=drive)}
    if got["state"] == "same":
        return {"ok": True, "words": W["nd_same"].format(drive=drive)}
    if got["state"] == "second":
        return {"ok": False, "words": W["nd_second"].format(drive=drive)}
    return {"ok": False, "words": W["nd_gone"].format(drive=drive)}


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    try:
        _, studio = locate(sys.argv[2])
    except SystemExit:
        print(json.dumps({"ok": False, "words": words()["opt_cant"]}))
        return 1
    studio = Path(studio)
    ask = {}
    if cmd in ("link", "set-naming", "set-next-drive"):
        try:
            ask = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
            assert isinstance(ask, dict)
        except (ValueError, AssertionError):
            ask = {}
    if cmd == "other-backups":
        out = {"backups": [{"i": i, "name": r["name"], "day": r["day"], "count": r["count"]} for i, r in enumerate(other_backups(studio))]}
    elif cmd == "link":
        out = link(studio, ask)
    elif cmd == "naming":
        out = naming(studio)
    elif cmd == "set-naming":
        out = set_naming(studio, ask)
    elif cmd == "next-drives":
        out = {"drives": [{"i": i, "name": r["name"], "free": r["free"], "now": r["now"]} for i, r in enumerate(next_drives(studio))]}
    elif cmd == "set-next-drive":
        out = set_next_drive(studio, ask)
    else:
        sys.exit(__doc__)
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
