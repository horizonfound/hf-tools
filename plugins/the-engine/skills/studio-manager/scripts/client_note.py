#!/usr/bin/env python3
"""The note to the client that goes with the sneak peeks.

Claude writes the note (that is voice work, not script work). This script keeps
everything around it: what the photographer told the Studio about how they
write, the facts Claude writes from, the finished draft, and the "Copy" card on
the report. Nothing is ever sent; the photographer pastes it into their own email.

    python3 client_note.py setup --sample-file <a note they sent before> [--tone warm|plain|playful] [--sign-off "Nicole"]
    python3 client_note.py setup --tone warm --sign-off "xo, Nicole"      (no sample: a tone instead)
    python3 client_note.py setup --off                                     (no notes, don't ask again)
    python3 client_note.py status                                          on / off / never asked

    python3 client_note.py told --night "<backup>" --text "Smith family at the beach, Sarah's the mom..."
                                                                  what they said about the card, kept for the look and the note
    python3 client_note.py told --night "<backup>" --text-file said.txt     the same, from a UTF-8 file (best on a PC)
    python3 client_note.py facts --night "<backup>" --shoot s1    what Claude has to write from (JSON)
    python3 client_note.py save --night "<backup>" --shoot s1 --to "Sarah" --subject "..." --body-file draft.txt
    python3 client_note.py save --night "<backup>" --shoot s1 --to "Sarah"      (just the name, before the draft)
    python3 client_note.py show --night "<backup>" [--shoot s1]

Settings live in the Studio File (~/.studio/studio.json, "note"): on, sample, tone,
sign_off. A night's notes live in its records, notes/<shoot id>.json: to, subject,
body, written. `save` rebuilds the report so the note card is on it at once.
Exit codes: 0 done, 1 a problem, 2 nothing there.
"""
import argparse
import errno
import json
import sys
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brand  # noqa: E402
import studio_file  # noqa: E402
from where import locate  # noqa: E402
import record_file  # noqa: E402  (a record that can't be read is never "nothing there")
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
this_computer.utf8_output()

TONES = {"warm": "warm and personal", "plain": "short and plain", "playful": "playful"}


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        # A PC only (as kit.py's say): Windows reports a reader that has gone away as "invalid argument" (EINVAL),
        # not as a broken pipe, and the work goes on, as it does on a Mac. A Mac raises anything else, as before.
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):   # unproven on a real PC
            raise


# ---- the Studio File side -------------------------------------------------------------

def settings():
    return studio_file.load().get("note", {})


def setup(sample=None, tone=None, sign_off=None, off=False):
    sf = studio_file.load()
    n = sf.setdefault("note", {})
    if off:
        n["on"] = False
    else:
        n["on"] = True
        if sample is not None:
            n["sample"] = sample.strip()
        if tone:
            n["tone"] = tone
        if sign_off is not None:
            n["sign_off"] = sign_off.strip()
    sf["note"] = n
    studio_file.save(sf)
    return n


def status():
    n = settings()
    if not n:
        return "never asked"
    return "on" if n.get("on") else "off"


# ---- a night's notes ------------------------------------------------------------------

def notes_dir(studio):
    return studio / "notes"


def load_note(studio, shoot_id):
    p = notes_dir(studio) / f"{shoot_id}.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            pass
    return {}


def save_note(studio, shoot_id, note):
    d = notes_dir(studio)
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{shoot_id}.json"
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(note, indent=1, ensure_ascii=False), encoding="utf-8")
    this_computer.replace(tmp, p)   # on a PC, waits a moment if the report's server is reading it right then
    return p


def all_notes(studio):
    """{shoot id: note} for every note written for this night."""
    out = {}
    d = notes_dir(studio)
    if d.is_dir():
        for p in sorted(d.glob("*.json")):
            try:
                out[p.stem] = json.loads(p.read_text(encoding="utf-8"))
            except ValueError:
                pass
    return out


def shoot_names(studio):
    """{shoot id: the name the photographer gave it, or the Studio's}, from the records. A record that can't be read
    right now gives none of its names (the report, which asks this, is still built)."""
    names = {}
    try:
        shoots = record_file.read(studio / "shoots.json", prev_if_missing=False)[0]
    except OSError:
        return names
    try:
        given = record_file.read(studio / "names.json", prev_if_missing=False)[0] or {}
    except OSError:
        given = {}
    for sh in (shoots or {}).get("shoots") or []:
        if isinstance(sh, dict) and sh.get("id"):
            names[sh["id"]] = given.get(sh["id"]) or sh.get("name") or sh.get("suggested") or sh["id"]
    return names


def nice_day(iso):
    try:
        d = date.fromisoformat(iso[:10])
    except (ValueError, TypeError):
        return iso or ""
    return f"{d.strftime('%A')}, {d.strftime('%B')} {d.day}"


def time_of_day(start, end):
    """'in the evening', 'in the morning', 'around midday', 'in the afternoon', from the capture times."""
    try:
        h0 = int(start[11:13])
        h1 = int(end[11:13]) if end else h0
    except (ValueError, TypeError):
        return ""
    mid = (h0 + h1) / 2
    if mid < 11:
        return "in the morning"
    if mid < 14:
        return "around midday"
    if mid < 17:
        return "in the afternoon"
    return "in the evening"


def due_for(studio, shoot_id):
    """The due date from the editing queue, if the shoot is in it (the queue's own rule for which row is this shoot's:
    its place, however it was typed, or the same drive under the name it had then)."""
    try:
        q = json.loads((studio_file.HOME / "queue.json").read_text(encoding="utf-8"))
        import edit_queue
        mine = edit_queue.rows_of({"shoots": [s for s in q.get("shoots", []) if isinstance(s, dict)]}, studio, shoot_id, edit_queue.note_for(studio))
    except (OSError, ValueError, AttributeError, TypeError):
        return None
    return mine[0].get("due") if mine else None


def due_words(iso):
    if not iso:
        return ""
    try:
        n = (date.fromisoformat(iso) - date.today()).days
    except ValueError:
        return ""
    if n <= 3:
        return "in the next few days"
    if n <= 10:
        return "in about a week"
    if n <= 17:
        return "in about two weeks"
    if n <= 24:
        return "in about three weeks"
    return "in about a month"


def told(studio):
    p = studio / "told.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8")).get("text", "")
        except ValueError:
            pass
    return ""


def peek_picture(studio, shoot_id, file):
    """Where a first-look picture is: sneak_peeks.preview_path's answer (two shoots that share a photo name keep
    theirs apart, drive safety N8), else the one place it always was."""
    try:
        import sneak_peeks
        got = sneak_peeks.preview_path(studio, shoot_id, file)
        if got:
            return Path(got)
    except Exception:  # noqa: BLE001  (a version without it, or it can't say)
        pass
    return studio / "sneak-peeks" / (Path(file).stem + ".jpg")


def facts(night, shoot_id):
    root, studio = locate(night)
    shoots = (record_file.read(studio / "shoots.json", prev_if_missing=False)[0] or {}).get("shoots") or []
    s = next((x for x in shoots if x["id"] == shoot_id), None)
    if not s:
        return None
    groups = {g["id"]: g for g in json.loads((studio / "groups.json").read_text(encoding="utf-8"))["groups"]} if (studio / "groups.json").exists() else {}
    gs = [groups[g] for g in s.get("groups", []) if g in groups]
    start = gs[0]["start"] if gs else ""
    end = gs[-1].get("end", "") if gs else ""
    peeks = []
    pj = studio / "sneak-peeks.json"
    if pj.exists():
        try:
            for pk in json.loads(pj.read_text(encoding="utf-8")).get("picks", []):
                if pk.get("shoot", shoot_id) == shoot_id:
                    peeks.append({"file": Path(pk["file"]).name, "why": pk.get("why", ""),
                                  "preview": str(peek_picture(studio, shoot_id, pk["file"]))})
        except ValueError:
            pass
    due = due_for(studio, shoot_id)
    note = load_note(studio, shoot_id)
    return {
        "shoot": shoot_names(studio).get(shoot_id, shoot_id),
        "shoot_id": shoot_id,
        "day": nice_day(start),
        "time_of_day": time_of_day(start, end),
        "photos": s.get("photos"),
        "lenses": sorted({l for g in gs for l in g.get("lenses", [])}),
        "recap": s.get("recap", ""),
        "due": due,
        "due_words": due_words(due),
        "sneak_peeks": peeks,
        "to": note.get("to", ""),
        "they_said": told(studio),
        "existing_note": bool(note.get("body")),
        "how_they_write": settings(),
    }


def rebuild_report(night):
    try:
        import report_page
        report_page.write_page(night)
    except Exception as ex:  # the note is saved either way; the report is a convenience
        say(f"(The report could not be rebuilt: {ex})")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("setup")
    st.add_argument("--sample-file")
    st.add_argument("--sample")
    st.add_argument("--tone", choices=sorted(TONES))
    st.add_argument("--sign-off")
    st.add_argument("--off", action="store_true")
    sub.add_parser("status")
    f = sub.add_parser("facts"); f.add_argument("--night", required=True); f.add_argument("--shoot", required=True)
    t = sub.add_parser("told"); t.add_argument("--night", required=True)
    tt = t.add_mutually_exclusive_group(required=True)
    tt.add_argument("--text", help="what they said, word for word")
    tt.add_argument("--text-file", help="the same, read from a UTF-8 text file (so on a PC it never passes through "
                                        "the command line, which can change quotes and $)")
    sv = sub.add_parser("save"); sv.add_argument("--night", required=True); sv.add_argument("--shoot", required=True)
    sv.add_argument("--to"); sv.add_argument("--subject"); sv.add_argument("--body"); sv.add_argument("--body-file")
    sh = sub.add_parser("show"); sh.add_argument("--night", required=True); sh.add_argument("--shoot")
    a = ap.parse_args()

    if a.cmd == "setup":
        sample = None
        if a.sample_file:
            sample = Path(a.sample_file).read_text(encoding="utf-8")
        elif a.sample:
            sample = a.sample
        n = setup(sample, a.tone, a.sign_off, a.off)
        if not n.get("on"):
            say(f"Client notes: off. {brand.name()} won't ask again.")
        else:
            say("Client notes: on. "
                + ("Matching the note you pasted" if n.get("sample") else f"Tone: {TONES.get(n.get('tone', 'warm'), 'warm and personal')}")
                + (f". Signed: {n['sign_off']}" if n.get("sign_off") else ". Sign-off not set yet") + ".")
        return 0
    if a.cmd == "status":
        say(status())
        return 0
    if a.cmd == "told":
        root, studio = locate(a.night)
        p = studio / "told.json"
        old = told(studio)
        said = a.text
        if a.text_file:
            try:
                said = Path(a.text_file).read_text(encoding="utf-8-sig")   # -sig: a PC's editors may start it with a BOM
            except (OSError, UnicodeDecodeError) as e:
                say(f"STOP: I couldn't read {a.text_file} ({e.__class__.__name__}). Nothing kept.")
                return 1
        text = (old + "\n" + said.strip()).strip() if old else said.strip()
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps({"text": text, "at": datetime.now().isoformat(timespec="seconds")}, indent=1, ensure_ascii=False), encoding="utf-8")
        this_computer.replace(tmp, p)
        say("Kept. It'll shape the names and the note.")
        return 0
    if a.cmd == "facts":
        d = facts(a.night, a.shoot)
        if d is None:
            say(f"STOP: no shoot {a.shoot} in that night's records.")
            return 1
        say(json.dumps(d, indent=1, ensure_ascii=False))
        return 0
    if a.cmd == "save":
        root, studio = locate(a.night)
        if a.shoot not in shoot_names(studio):
            say(f"STOP: no shoot {a.shoot} in that night's records.")
            return 1
        note = load_note(studio, a.shoot)
        if a.to is not None:
            note["to"] = a.to.strip()
        if a.subject is not None:
            note["subject"] = a.subject.strip()
        body = Path(a.body_file).read_text(encoding="utf-8") if a.body_file else a.body
        if body is not None:
            note["body"] = body.strip() + "\n"
            note["written"] = datetime.now().isoformat(timespec="seconds")
        if not note:
            say("Nothing to save.")
            return 2
        p = save_note(studio, a.shoot, note)
        rebuild_report(a.night)
        what = "draft" if body is not None else "name"
        say(f"Saved the {what} for {shoot_names(studio)[a.shoot]}" + (f" (to {note['to']})" if note.get("to") else "") + ". It's on the report with a Copy button.")
        return 0
    if a.cmd == "show":
        root, studio = locate(a.night)
        names = shoot_names(studio)
        notes = all_notes(studio)
        if a.shoot:
            notes = {k: v for k, v in notes.items() if k == a.shoot}
        if not notes:
            say("No notes written for this backup yet.")
            return 2
        for sid, n in notes.items():
            say(f"--- {names.get(sid, sid)}" + (f", to {n['to']}" if n.get("to") else ""))
            if n.get("subject"):
                say(f"Subject: {n['subject']}")
            say(n.get("body", "(no draft yet)"))
        return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (studio_file.Unreadable, studio_file.NotSaved, record_file.Unreadable) as ex:     # said, never a Python error; nothing was saved
        say("STOP: " + (getattr(ex, "words", "") or studio_file.OUR_WORDS["not_saved"]))
        sys.exit(2)
