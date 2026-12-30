#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import errno
import json
import os
import re
import stat
import subprocess
import threading
import unicodedata
import time
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import backup_lock
import cards
import clips
import studio_file
from where import locate, same_place
import this_computer
import record_file
this_computer.utf8_output()

SAYS = {
    "already": "This card is already safe",
    "settled": "This backup is finished and settled",
    "damaged": "This card was backed up, but",
    "cant_tell": "I can't tell whether this card is already backed up",
    "join": "A rename or join of this backup has to finish first",
    "unlisted": "Keep the card: not everything on it could be read",
}
OUR_WORDS = {
    "only_a_folder": ("{drive} isn't plugged in right now. There is only a plain folder with its name, on this computer's "
                      "own disk, so nothing was copied. Plug the drive in, then start the backup again."),
    "cant_tell": (SAYS["cant_tell"] + ": that backup's list of files can't be read right now. Nothing was copied. "
                  "Say 'copy it again' for a fresh copy."),
    "damaged": (SAYS["damaged"] + " {n} of its photos on your drive {are} damaged: {they} not the size {they2} copied "
                "at, and nobody saved {them}. Say 'copy it again' for a fresh copy."),
    "damaged_found": (SAYS["damaged"] + " {n} of its photos on your drive no longer {match} what came off the card, and may be "
                      "damaged. Keep the card. Say 'copy it again' for a fresh copy."),
    "unlisted": (SAYS["unlisted"] + ". What could be read is copied and checked; the report names the folder that "
                 "could not."),
    "cant_read": ("This backup's own records can't be read right now ({what}), so I have stopped before changing "
                  "anything. Nothing on the card or the drive was changed. Tell the Assistant."),
    "list_put_back": ("(This backup's list of files could not be read, so I put back the copy of it saved just before. "
                      "Nothing else was changed.)"),
    "join": SAYS["join"] + ". Nothing was copied. Finish it, then say backup now.",
    "cant_show": ("6b. No first-look photos for {names}: its photos are a kind this " + this_computer.COMPUTER + " can't show. "
                  "They are copied, checked and in their folder like any other."),
    "drive_question": "5. ONE QUESTION before this backup: is this drive theirs. Nothing is copied and nothing is saved yet.",
    "not_noted": ("   (I couldn't add this card to the list of cards already backed up just now, so another day I may copy "
                  "it again. The backup itself carries on.)"),
    "list_again": "(One of this backup's own lists, {what}, could not be used, so I'm making it again from the copied photos. The old one is kept beside it.)",
    "second_owed": " The second copy is still to be made.",
    "second_owed_check": ("NOTE: the second copy of this backup is not made, or not finished. Run the same command without --check "
                          "and it is; the card is not copied again."),
    "their_folder": 'You already have a folder called {folder} with files in it. Give this backup another name.',
    "their_folder_auto": '(You already have a folder called "{folder}" with files in it, so this backup is called "{name}".)',
    "set_aside_at": "What was moved out of the way is kept here: {place}",
    "not_listed": ("The backup itself is whole: every photo is copied, checked and in its folder. But I couldn't put "
                   "its shoots on Your backups just now, because the Assistant's own files on this {computer} could not "
                   "be saved. Nothing is lost. Back up the same card (or folder) again and I'll add them; nothing "
                   "is copied twice."),
    "listed_later": ("(Your list of shoots is in use right now, so this backup's shoots go on Your backups the next "
                     "time I look at it.)"),
    "listed_now": "(Its shoots were missing from Your backups, so I put them there.)",
    "still_not_listed": ("(Its shoots are not on Your backups yet, and I couldn't add them just now. The photos are fine. "
                         "I'll try again the next time I look at it.)"),
    "unlisted_not_marked": "   (not everything on the card could be read, so the card is NOT marked as backed up)",
    "unlisted_folder": ("Not everything in the folder could be read. What could be read is copied and checked; the report "
                        "names what could not."),
    "unlisted_not_marked_folder": "   (not everything in the folder could be read, so it is not marked as fully backed up)",
    "unlisted_that_time": "Not everything on the card could be read that time, so the card is not marked safe.",
    "unlisted_that_time_folder": "Not everything in the folder could be read that time, so it is not marked as fully backed up.",
}


_GONE = set()


def _reader_gone(e):
    return isinstance(e, BrokenPipeError) or (this_computer.WINDOWS and isinstance(e, OSError) and e.errno == errno.EINVAL)


def _let_go(which):
    _GONE.add(which)
    stream = sys.stdout if which == "out" else sys.stderr
    try:
        fd = os.open(os.devnull, os.O_WRONLY)
        try:
            os.dup2(fd, stream.fileno())
        finally:
            os.close(fd)
    except (OSError, ValueError, AttributeError):
        null = open(os.devnull, "w", encoding="utf-8")
        if which == "out":
            sys.stdout = null
        else:
            sys.stderr = null


def say(msg):
    try:
        print(msg, flush=True)
    except OSError as e:
        if not _reader_gone(e):
            raise
        _let_go("out")


def _can_close(stream):
    try:
        mode = os.fstat(stream.fileno()).st_mode
    except (OSError, ValueError, AttributeError):
        return False
    return stat.S_ISFIFO(mode) or stat.S_ISSOCK(mode)


def _same_pipe(a, b):
    try:
        x, y = os.fstat(a.fileno()), os.fstat(b.fileno())
    except (OSError, ValueError, AttributeError):
        return False
    return x.st_ino != 0 and (x.st_dev, x.st_ino) == (y.st_dev, y.st_ino)


def _relay(src, which):
    try:
        while True:
            try:
                chunk = os.read(src.fileno(), 65536)
            except OSError:
                return
            if not chunk:
                return
            if which in _GONE:
                continue
            stream = sys.stdout if which == "out" else sys.stderr
            try:
                stream.buffer.write(chunk)
                stream.buffer.flush()
            except Exception as e:
                if isinstance(e, OSError) and _reader_gone(e):
                    _let_go(which)
                else:
                    _GONE.add(which)
    finally:
        try:
            src.close()
        except OSError:
            pass


def run(script, *args):
    cmd = this_computer.awake_command([sys.executable, str(HERE / script), *map(str, args)])
    outputs = (("out", sys.stdout), ("err", sys.stderr))
    if not any(which in _GONE or _can_close(stream) for which, stream in outputs):
        return subprocess.run(cmd, **backup_lock.for_a_step()).returncode
    for which, stream in outputs:
        if which in _GONE:
            continue
        try:
            stream.flush()
        except OSError as e:
            if not _reader_gone(e):
                raise
            _let_go(which)
    route = {which: subprocess.DEVNULL if which in _GONE else (subprocess.PIPE if _can_close(stream) else None)
             for which, stream in outputs}
    if route["out"] == subprocess.PIPE and route["err"] == subprocess.PIPE and _same_pipe(sys.stdout, sys.stderr):
        route["err"] = subprocess.STDOUT
    p = subprocess.Popen(cmd, stdout=route["out"], stderr=route["err"], **backup_lock.for_a_step())
    relays = [threading.Thread(target=_relay, args=(src, which), daemon=True)
              for src, which in ((p.stdout, "out"), (p.stderr, "err")) if src is not None]
    for t in relays:
        t.start()
    try:
        code = p.wait()
    except BaseException:
        p.kill()
        p.wait()
        raise
    finally:
        for t in relays:
            t.join(timeout=10)
    return code


def fresh(a, b):
    return a.exists() and (not b.exists() or a.stat().st_mtime >= b.stat().st_mtime)


def gb(n):
    return f"{n / 1e12:.1f} TB" if n >= 1e12 else f"{n / 1e9:.0f} GB"


def pictures_missing():
    try:
        import pictures
        if pictures.use_sips():
            return None
        ok, how = pictures.ready()
        return None if ok else how
    except Exception:
        return None


def stop_without_pictures():
    why = pictures_missing()
    if why:
        say("STOP, before going on:")
        say(f"  - {why}")
        sys.exit(2)


def preflight(source, dest, second, as_folder=False):
    problems = []
    why = pictures_missing()
    if why:
        problems.append(why)
    if not source.is_dir():
        problems.append(f"The card is not there: {source}")
        return problems
    try:
        files = cards.files_on(source)
    except OSError as e:
        return [f"Cannot read the card ({e.__class__.__name__})."]
    if not files:
        problems.append(f"Nothing on the card to copy: {source}")
        return problems
    need = sum(s for _, s in files)
    from backup import onto_itself
    from backup import on_a_card
    onto_card = onto_itself(source, dest, "the backup") or on_a_card(dest)
    if onto_card:
        problems.append(onto_card)
    if second is not None:
        why = onto_itself(source, second, "the second copy") or on_a_card(second)
        if why and why not in problems:
            problems.append(why)
    if not dest.is_dir():
        problems.append(f"The drive is not plugged in or the folder is not there: {dest}")
    elif onto_card:
        pass
    else:
        try:
            probe = dest / ".studio-write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
        except OSError:
            problems.append(f"Cannot write to the drive: {dest}")
    if second and not second.is_dir():
        problems.append(f"The second-copy folder is not there: {second}")
    from backup import biggest_does_not_fit, source_kind
    for root in (dest, second):
        if root is not None and root.is_dir():
            why = biggest_does_not_fit(files, root, folder=as_folder or source_kind(source) != "card")
            if why and why not in problems:
                problems.append(why)
    per_copy = need * 1.05 + 2 * 1024 ** 3
    by_dev = {}
    for label, root in (("the drive", dest), ("the second-copy drive", second)):
        if root is None or not root.is_dir():
            continue
        dev = os.stat(root).st_dev
        by_dev.setdefault(dev, {"labels": [], "root": root, "need": 0})
        by_dev[dev]["labels"].append(label)
        by_dev[dev]["need"] += per_copy
    for d in by_dev.values():
        free = this_computer.free_bytes(d["root"])
        if free is None:
            problems.append(f"Cannot tell how much room is on {' and '.join(d['labels'])}: {d['root']}")
            continue
        if free < d["need"]:
            both = len(d["labels"]) > 1
            problems.append(f"Not enough room on {' and '.join(d['labels'])}{' (they are the same drive)' if both else ''}: "
                            f"the card holds {gb(need)}{' and both copies go there' if both else ''}, about {gb(d['need'])} is needed, "
                            f"and there is {gb(free)} free. Free up about {gb(d['need'] - free)} or pick another drive.")
    return problems


def read_or_stop(path, prev=True, missing=None):
    try:
        return record_file.read(path, prev=prev, missing=missing)[0]
    except record_file.Unreadable:
        say("STOP, before going on:")
        say("  - " + OUR_WORDS["cant_read"].format(what=Path(path).name))
        sys.exit(2)


def list_or_stop(manifest):
    try:
        m, how = record_file.read(manifest)
    except record_file.Unreadable:
        say("STOP, before going on:")
        say("  - " + OUR_WORDS["cant_read"].format(what=Path(manifest).name))
        sys.exit(2)
    if how == "prev" and m is not None:
        try:
            record_file.write_whole(manifest, m, prev=True)
            say(OUR_WORDS["list_put_back"])
        except OSError:
            pass
    return m


def groups_of(studio):
    got = read_or_stop(Path(studio) / "groups.json", prev=False)
    if not isinstance(got, dict) or not isinstance(got.get("groups"), list):
        say("STOP, before going on:")
        say("  - " + OUR_WORDS["cant_read"].format(what="groups.json"))
        sys.exit(2)
    return got["groups"]


def another_card(studio, source, name):
    mpath = studio / "manifest.json"
    try:
        manifest, _ = record_file.read(mpath)
    except record_file.Unreadable:
        return OUR_WORDS["cant_read"].format(what="manifest.json")
    if manifest is None:
        return None
    from backup import inventory, not_this_card
    files, _ = inventory(source)
    return not_this_card(manifest, source, files, name)


def photos_gone(root, studio):
    try:
        import second_copy as rules
        got = rules.not_in_place(root, studio)
    except (Exception, SystemExit):
        return None
    if got is None:
        return None
    try:
        gone, total = got
    except (TypeError, ValueError):
        return None
    if not total:
        return None
    return gone, total


def join_in_hand(studio):
    try:
        import second_copy as rules
        return bool(rules.join_in_hand(studio))
    except Exception:
        return False


def held_backup(root, studio, card=None):
    if join_in_hand(studio):
        return "join", None
    try:
        manifest, _ = record_file.read(Path(studio) / "manifest.json")
    except record_file.Unreadable:
        return "cant-tell", None
    if not manifest or not manifest.get("files"):
        return "cant-tell", None
    got = photos_gone(root, studio)
    if got is None:
        return "cant-tell", None
    if got[0]:
        return "gone", got
    try:
        import second_copy as rules
        changed = rules.changed_in_place(root, studio, card=card)
    except Exception:
        changed = None
    if isinstance(changed, dict) and changed.get("damaged"):
        try:
            import settle
            settle.note_found(studio, rules.damaged_files(root, studio, card=card))
        except Exception:
            pass
        return "damaged", int(changed["damaged"])
    kept = keep_card(studio)
    if kept.get("damaged"):
        return "damaged", len(kept["damaged"])
    if kept.get("missing"):
        return "gone", (len(kept["missing"]), got[1])
    if changed is None and join_in_hand(studio):
        return "join", None
    if kept.get("unread"):
        return "cant-tell", None
    return "safe", None


def keep_card(studio):
    try:
        import settle
        return settle.keep_card(studio)
    except (Exception, SystemExit):
        return {}


def say_keep(studio):
    line = keep_card(studio).get("line")
    if line:
        say(line)


UNREAD_WAIT = 8.0


def not_safe_after_all(studio):
    kept, until = keep_card(studio), time.monotonic() + UNREAD_WAIT
    while kept.get("unread") and time.monotonic() < until:
        time.sleep(0.5)
        kept = keep_card(studio)
    line = kept.get("line")
    if line:
        say("\n" + line)
        say(f"Report: {Path(studio) / 'report.html'}")
        sys.exit(1)


def part_missing(studio):
    try:
        m = record_file.read(Path(studio) / "manifest.json")[0] or {}
        return bool(m.get("unlisted") or m.get("not_here"))
    except OSError:
        return False


def damaged_words(n, held, card=None):
    try:
        import second_copy as rules
        by_size = bool((rules.changed_in_place(*held, card=card) or {}).get("damaged"))
    except Exception:
        by_size = True
    if not by_size:
        return OUR_WORDS["damaged_found"].format(n=f"{n:,}", match="matches" if n == 1 else "match")
    return OUR_WORDS["damaged"].format(n=f"{n:,}", are="is" if n == 1 else "are", they="it is" if n == 1 else "they are",
                                       they2="it was" if n == 1 else "they were", them="it" if n == 1 else "them")


def gone_words(gone, total, root):
    return (f"{gone:,} of its {total:,} files {'is' if gone == 1 else 'are'} no longer where the backup put them in {root} "
            f"(moved, renamed or deleted since)")


CARD_KEY = "card-key.json"
LOOK_BACK = 20


def note_card(source, session):
    fp, listed = None, False
    try:
        fp = cards.register(source, session)
        if (fp or {}).get("partial"):
            from backup import inventory_full
            folder = (record_file.look(locate(session)[1] / "manifest.json")[1] or {}).get("source_kind") == "folder"
            say(OUR_WORDS["not_noted"] if inventory_full(source, cloud=folder)["complete"] else
                OUR_WORDS["unlisted_not_marked" + ("_folder" if folder else "")])
        else:
            listed = cards.made_from(cards.kept(fp), locate(session)[1]) is True
            if not listed:
                say(OUR_WORDS["not_noted"])
    except (OSError, SystemExit):
        say(OUR_WORDS["not_noted"])
    try:
        fp = fp if isinstance(fp, dict) else cards.fingerprint(source)
        _, studio = locate(session)
        note = {"key": cards.key(fp), "count": fp["count"], "bytes": fp["bytes"]}
        if fp.get("listing"):
            note["listing"] = fp["listing"]
        if not fp.get("partial") and record_file.look(studio / CARD_KEY, wait=0)[1] != note:
            record_file.write_whole(studio / CARD_KEY, note)
    except (OSError, SystemExit, KeyError, TypeError):
        pass
    return listed


def card_list_in_doubt():
    try:
        return cards.state() != "ok" or not (cards.load() or {}).get("cards")
    except Exception:
        return True


def on_the_drive(source, dest, fp):
    from backup import inventory_full, not_copied, not_this_card
    if not fp or fp.get("partial"):
        return None
    found = []
    try:
        for r in (Path(dest).expanduser() / ".studio").iterdir():
            try:
                found.append(((r / "settled.json").stat().st_mtime, str(r)))
            except OSError:
                continue
    except OSError:
        return None
    files, other = None, None
    size = (fp["count"], fp["bytes"])
    for _, r in sorted(found, reverse=True)[:LOOK_BACK]:
        r = Path(r)
        note = record_file.look(r / CARD_KEY, wait=0)[1]
        if note and (note.get("count"), note.get("bytes")) != size:
            continue
        state, m = record_file.look(r / "manifest.json")
        if state != "ok" or m.get("sample") or m.get("problems") or m.get("unlisted") or m.get("not_here"):
            continue
        listed = m.get("files") or {}
        if not listed or (len(listed), sum(e.get("size") or 0 for e in listed.values())) != size:
            continue
        if not all((e.get("dest") or {}).get("ok") for e in listed.values()):
            continue
        if files is None:
            inv = inventory_full(source)
            if not inv["complete"]:
                return None
            files = inv["files"]
        if not_copied(m, Path(source), files) or not_this_card(m, Path(source), files, r.name) is not None:
            continue
        root, studio = locate(r)
        verdict, _ = held_backup(root, studio, card=source)
        held = {"root": str(root), "studio": str(studio), "folder": str(studio),
                "when": str((record_file.look(r / "settled.json")[1] or {}).get("when") or m.get("finished") or "")}
        if verdict == "safe":
            return held
        if verdict in ("damaged", "join") and other is None:
            other = held
    return other


PARTLY_READ = "partly-read.json"


def note_partly_read(studio, m):
    try:
        files = m.get("files") or {}
        record_file.write_whole(Path(studio) / PARTLY_READ, {"count": len(files), "bytes": sum(e.get("size") or 0 for e in files.values())})
    except (OSError, AttributeError, TypeError):
        pass


def partly_read_before(source, dest):
    from backup import inventory_full, not_copied, not_this_card, source_kind
    try:
        found = [r for r in (Path(dest).expanduser() / ".studio").iterdir() if (r / PARTLY_READ).exists() and (r / "settled.json").exists()]
    except OSError:
        return None
    looked = {}
    for r in sorted(found, key=lambda x: x.name, reverse=True)[:LOOK_BACK]:
        state, m = record_file.look(r / "manifest.json")
        if state != "ok" or m.get("sample") or m.get("problems") or not m.get("finished") or not (m.get("unlisted") or m.get("not_here")):
            continue
        listed = m.get("files") or {}
        if not listed or not all((e.get("dest") or {}).get("ok") for e in listed.values()):
            continue
        cloud = m.get("source_kind") == "folder" or source_kind(Path(source)) != "card"
        if cloud not in looked:
            looked[cloud] = inventory_full(source, cloud=cloud)
        inv = looked[cloud]
        if inv["unlisted"] != (m.get("unlisted") or []) or inv["not_here"] != sorted(m.get("not_here") or []) or len(inv["files"]) != len(listed):
            continue
        if not_copied(m, Path(source), inv["files"]) or not_this_card(m, Path(source), inv["files"], r.name) is not None:
            continue
        root, studio = locate(r)
        if held_backup(root, studio, card=source)[0] in ("safe", "damaged", "join"):
            return studio
    return None


def waiting_for_a_look(studio, source=None, over=False, fingerprint=None):
    try:
        if over:
            backup_lock.clear_waiting(studio, source)
        else:
            backup_lock.note_waiting(studio, source, fingerprint)
    except Exception:
        pass


def settle_ended_badly(code, session):
    if code == 3:
        sys.exit(3)
    try:
        _, studio = locate(session)
        run("report_page.py", studio)
    except (OSError, SystemExit):
        pass
    sys.exit(1)


def finish_settle(studio, second=None, asked=False):
    code = run("settle.py", studio)
    if code not in (0, 6):
        settle_ended_badly(code, studio)
    run("first_look.py", studio)
    run("report_page.py", studio)
    if second:
        say("7b. The second copy")
        second_copy_after(studio, second, asked=asked)
    if not put_on_your_backups(studio):
        say(f"Report: {studio / 'report.html'}")
        sys.exit(1)
    not_safe_after_all(studio)
    say(f"\nDone. Report: {studio / 'report.html'}")


def their_own_folder(folder):
    from backup import OWN_FILES
    folder = Path(folder)
    if not folder.is_dir():
        return True
    unread = []
    for dirpath, dirnames, filenames in os.walk(folder, onerror=unread.append):
        for d in list(dirnames):
            if os.path.islink(os.path.join(dirpath, d)):
                return True
            if d == "_studio" and Path(dirpath) == folder:
                dirnames.remove(d)
        if any(not (fn in OWN_FILES or fn.startswith("._") or fn.endswith(".studio-partial")) for fn in filenames):
            return True
    return bool(unread)


def folder_for(source, dest, date, name, auto, again=False):
    from backup import inventory, not_this_card, not_copied
    files = None
    base = name.strip()
    if not again:
        had = partly_read_before(source, dest)
        if had is not None:
            return Path(dest).expanduser() / had.name, had, base, None
    for n in range(1, 100):
        cand = base if n == 1 else f"{base} {n}"
        session = Path(dest).expanduser() / this_computer.safe_name(f"{date} {cand}", limit=120)
        st = None
        mpath = session / "_studio" / "manifest.json"
        if not mpath.exists() and not record_file.prev_path(mpath).exists():
            try:
                _, st = locate(session)
                if st.parent.name != ".studio":
                    raise SystemExit
            except SystemExit:
                st = None
                if not session.exists() or not their_own_folder(session):
                    return session, None, cand, None
                if auto:
                    continue
                return session, None, cand, OUR_WORDS["their_folder"].format(folder=session.name)
            mpath = st / "manifest.json"
        away = st is not None and (st / "settled.json").exists()
        try:
            manifest, _ = record_file.read(mpath)
        except record_file.Unreadable:
            manifest = None
        if manifest is not None and st is not None and not manifest.get("files"):
            manifest = None
        why = "unreadable"
        cant_tell = st is not None and manifest is None
        if manifest is not None:
            if files is None:
                files, _ = inventory(Path(source))
            why = not_this_card(manifest, Path(source), files, cand)
            if why is None and st is not None and not_copied(manifest, Path(source), files):
                why = (f"A finished backup called \"{cand}\" is already on the drive and does not hold everything on this "
                       f"card. Give this card its own name, like \"{cand} 2\", and run it again.")
            if why is None and st is not None and not away:
                if again and auto:
                    why = "taken"
            elif why is None and st is not None:
                joining = join_in_hand(st)
                if joining and not again:
                    return session, None, cand, OUR_WORDS["join"]
                root = st.parent.parent
                got = (0, 1) if joining else photos_gone(root, st)
                if got is None:
                    why, cant_tell = "unreadable", True
                elif got[0]:
                    gone, total = got
                    why = (f"A finished backup called \"{cand}\" is on the drive, but {gone_words(gone, total, root)}. "
                           f"Give this card its own name, like \"{cand} 2\", and run it again to copy it afresh.")
                elif again and auto:
                    why = "taken"
        if why is None:
            return session, st, cand, None
        if cant_tell and not again:
            return session, None, cand, OUR_WORDS["cant_tell"]
        if not auto:
            if why == "unreadable":
                why = (f"A backup called \"{cand}\" is already on the drive and I can't read its records. "
                       f"Give this card its own name, like \"{cand} 2\", and run it again.")
            return session, None, cand, why
    return session, None, cand, "Too many backups share this name today. Give this card a name of its own."


def backups_already_on(place):
    try:
        top = next((d["path"] for d in studio_file.drives() if studio_file._inside(place, d["path"])), None)
        rows = [f for f in studio_file.find_existing() if f.get("backups") and studio_file._inside(f["path"], top)] if top else []
        if len(rows) == 1 and not this_computer.same_place(rows[0]["path"], place) and not this_computer.same_place(rows[0]["path"], top):
            return rows[0]["path"], Path(rows[0]["path"]).name
    except Exception:
        pass
    return None


def only_a_folder(drives, dest):
    if this_computer.WINDOWS or not drives.get("session_id") or not dest or not same_place(drives.get("session"), dest):
        return False
    try:
        row, _ = this_computer._volume_at(dest)
        return bool(row and row.get("system")) and Path(dest).is_dir()
    except Exception:
        return False


def second_copy_after(session, second, asked=False):
    yes = ["--asked"] if asked else []
    try:
        code = run("second_copy.py", session, "--to", second, *yes)
        if code == 0:
            return
        words = None
        if code == 2:
            r = subprocess.run([sys.executable, str(HERE / "second_copy.py"), str(session), "--to", str(second), "--check", "--json", *yes],
                               capture_output=True, encoding="utf-8", errors="replace", timeout=600)
            try:
                words = json.loads((r.stdout or "").strip().splitlines()[-1]).get("words")
            except (ValueError, IndexError, AttributeError):
                words = None
            _, studio = locate(session)
            note = {"when": datetime.now().isoformat(timespec="seconds"),
                    "drive": this_computer.drive_words(second) or "your second drive", "there": True}
            if words:
                note["words"] = f"No second copy yet, so there's one copy for now. {words}"
            record_file.write_whole(studio / "second-missed.json", note)
            run("report_page.py", studio)
        say("   (the second copy is not made: one copy for now. The backup itself is whole, and the report says so, "
            "with its Make a second copy button)")
    except Exception as e:
        say(f"   (the second copy could not be tried: {e.__class__.__name__}. One copy for now)")


def second_owed(studio, second):
    if not second:
        return False
    try:
        import second_copy as rules
        return rules.status(studio)["state"] != "done"
    except (Exception, SystemExit):
        return True


def second_now(studio, second, asked, check):
    if check:
        say(OUR_WORDS["second_owed_check"])
        return
    say("7b. The second copy")
    second_copy_after(studio, second, asked=asked)


QUEUE_BUSY = 3
OWED = "register-owed.json"


def _still_owed(studio, owed):
    note = Path(studio) / OWED
    try:
        if owed:
            record_file.write_whole(note, {"register_owed": True, "when": datetime.now().isoformat(timespec="seconds")})
        elif note.exists():
            note.unlink()
    except OSError:
        pass


def put_on_your_backups(studio):
    code = run("edit_queue.py", "register", "--night", studio)
    there = code == 0 or (code != QUEUE_BUSY and on_your_backups(studio) is True)
    _still_owed(studio, not there)
    if there:
        return True
    if code == QUEUE_BUSY:
        say(OUR_WORDS["listed_later"])
        return True
    say(OUR_WORDS["not_listed"].format(computer=this_computer.COMPUTER))
    return False


def on_your_backups(studio):
    try:
        import edit_queue
        q = edit_queue.load()
        _, st, shoots, _, _ = edit_queue.night_shoots(studio)

        def listed(sid):
            if edit_queue.existing(q, st, sid) is not None:
                return True
            for x in q["shoots"]:
                if x.get("shoot") != sid or not x.get("studio") or Path(x["studio"]).name != st.name:
                    continue
                if not os.path.exists(x["studio"]) or os.path.samefile(x["studio"], st):
                    return True
            return False
        return all(listed(s["id"]) for s in shoots)
    except (Exception, SystemExit):
        return None


def shoots_missing(studio):
    studio = Path(studio)
    if (studio / OWED).exists():
        return True
    if not (studio / "shoots.json").exists():
        return False
    return on_your_backups(studio) is not True


def catch_up(studio, check):
    if check:
        return
    log = record_file.look(Path(studio) / "settle-log.json", wait=0)[1] or {}
    if any(isinstance(log.get(k), dict) and log[k].get("state") == "retry" for k in ("kits_follow", "queue_follow")):
        try:
            subprocess.run([sys.executable, str(HERE / "settle.py"), str(studio)], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=600, **backup_lock.for_a_step())
        except (OSError, subprocess.SubprocessError):
            pass
    if not shoots_missing(studio):
        return
    try:
        code = subprocess.run([sys.executable, str(HERE / "edit_queue.py"), "register", "--night", str(studio)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600,
                              **backup_lock.for_a_step()).returncode
    except (OSError, subprocess.SubprocessError):
        code = 1
    if code not in (0, QUEUE_BUSY) and on_your_backups(studio) is True:
        code = 0
    _still_owed(studio, code != 0)
    say(OUR_WORDS["listed_now" if code == 0 else "still_not_listed"])


def nothing_moved_yet(studio):
    log = Path(studio) / "sort-log.json"
    return not log.exists() and not record_file.prev_path(log).exists()


def make_again(studio, name):
    try:
        aside = record_file.set_aside(Path(studio) / name)
    except OSError:
        aside = None
    if aside:
        say(OUR_WORDS["list_again"].format(what=name))
    return bool(aside)


def mend_lists(studio, by_time):
    if not nothing_moved_yet(studio):
        return
    for name, key in (("index.json", "photos"), ("groups.json", "groups")) + ((("shoots.json", "shoots"),) if by_time else ()):
        state, got = record_file.look(Path(studio) / name)
        if state == "damaged" or (state == "ok" and not isinstance(got.get(key), list)):
            make_again(studio, name)


def check_shoots(studio):
    groups = [g["id"] for g in groups_of(studio)]
    try:
        shoots = json.loads((studio / "shoots.json").read_text(encoding="utf-8"))["shoots"]
    except (ValueError, KeyError, OSError) as e:
        return f"shoots.json could not be read ({e.__class__.__name__})"
    seen = []
    for s in shoots:
        if not s.get("id") or not s.get("suggested") or not s.get("groups"):
            return f"a shoot is missing id, suggested name or groups: {s}"
        seen += s["groups"]
    missing = [g for g in groups if g not in seen]
    doubled = [g for g in seen if seen.count(g) > 1]
    if missing or doubled:
        return f"groups not assigned: {missing}; assigned twice: {doubled}"
    return None


BY_TIME_GAP_MIN = 240
BY_TIME_PICKS = False
BY_TIME_NEW_DAY_SPLITS = False
PLACEHOLDER = "Shoot {n}"
BY_TIME = "the backup, by time"


def by_time_grouped(studio):
    try:
        g = json.loads((studio / "groups.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return float(g.get("gap_minutes") or 0) == float(BY_TIME_GAP_MIN) and bool(g.get("across_midnight")) == (not BY_TIME_NEW_DAY_SPLITS)


def same_name(name):
    return unicodedata.normalize("NFC", str(name)).casefold()


def names_taken(folder):
    try:
        return {same_name(x.name) for x in Path(folder).iterdir()}
    except OSError:
        return set()


def by_time_shoots(session, studio, shoot_name=None):
    from sort import safe_folder
    groups = groups_of(studio)
    naming = studio_file.load().get("naming", {})
    taken = names_taken(Path(session).parent) | names_taken(session)
    typed = " ".join(str(shoot_name or "").split())
    shoots, n = [], 0
    for i, g in enumerate(groups, 1):
        def folder_of(name):
            return safe_folder(studio_file.render(naming, name, g["start"])) if naming.get("folder_pattern") else safe_folder(name)
        name = None
        if typed and len(groups) == 1 and same_name(folder_of(typed)) not in taken:
            name = typed
        while name is None:
            n += 1
            cand = PLACEHOLDER.format(n=n)
            if same_name(folder_of(cand)) not in taken:
                name = cand
        taken.add(same_name(folder_of(name)))
        shoots.append({"id": f"s{i}", "suggested": name, "groups": [g["id"]], "photos": g.get("photos", g.get("count", 0)),
                       "recap": "", "why": f"split by time: the camera was quiet for {BY_TIME_GAP_MIN // 60} hours or more before it"
                       if i > 1 else "the first photos on the card",
                       "placeholder": name != typed})
    record_file.write_whole(studio / "shoots.json", {"decided_by": BY_TIME, "gap_minutes": BY_TIME_GAP_MIN, "shoots": shoots},
                            ensure_ascii=False)
    used = bool(typed) and len(shoots) == 1 and shoots[0]["suggested"] == typed
    if typed and not used:
        try:
            import client_note
            old = client_note.told(studio)
            line = f"Shoot name typed before the backup: {typed}"
            if line not in (old or ""):
                record_file.write_whole(studio / "told.json", {"text": ((old + "\n") if old else "") + line,
                                                               "at": datetime.now().isoformat(timespec="seconds")},
                                        ensure_ascii=False)
        except Exception:
            pass
    return shoots, used


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source")
    ap.add_argument("--dest", help="the session drive or folder")
    ap.add_argument("--name")
    ap.add_argument("--second", default=None)
    ap.add_argument("--second-asked", action="store_true", help="ONLY after their yes: the --second drive sits in a card reader and they have "
                    "said it is a drive they never format (D5)")
    ap.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"))
    ap.add_argument("--session", help="an existing session folder, to continue")
    ap.add_argument("--gap", default=None, help="quiet minutes that start a new group (15; with --by-time, 240)")
    ap.add_argument("--by-time", action="store_true", help="nobody looks: shoots are split by time alone (four quiet hours), named with placeholders, and the six first-look photos are chosen by a script; never stops with exit 4 or 7")
    ap.add_argument("--no-second", action="store_true", help="make no second copy by itself, whatever second drive is on file (a backup started from a page: the page asks each time, and the job makes that copy afterwards)")
    ap.add_argument("--shoot-name", default=None, help="with --by-time: the shoot's name, used only when the card holds exactly one shoot")
    ap.add_argument("--budget", default=None, help="seconds the copy may run before pausing cleanly")
    ap.add_argument("--no-open", action="store_true", help="(kept for old callers; the report is never opened by the backup now)")
    ap.add_argument("--open", action="store_true", help="show the report of a finished backup in the browser (via serve_report.py in its own pane)")
    ap.add_argument("--as-folder", action="store_true", help="what is backed up was picked as a folder on a page, whatever is inside it: never called a memory card")
    ap.add_argument("--again", action="store_true", help="copy even if the ledger says this card is already backed up")
    ap.add_argument("--set-aside-differing", action="store_true", help="ONLY after their yes: files on the drive that the last run reported "
                    "as different from the card's are moved into the backup's set-aside folder (never deleted) and the card's own are copied")
    ap.add_argument("--no-peeks", action="store_true", help="skip the first-look photos (the backup still finishes and settles)")
    ap.add_argument("--check", action="store_true", help="preflight only: is everything in place for the night to run unattended? (a few seconds)")
    ap.add_argument("--sample", type=int, default=None, help="a TEST only: copy just the first N files of the card; the card is never marked safe")
    ap.add_argument("--with", dest="with_", default=None, help="the first card's backup of this shoot: this card is linked to it, so the report shows every card on one page")
    a = ap.parse_args()
    if a.gap is None:
        a.gap = str(BY_TIME_GAP_MIN) if a.by_time else "15"

    full = studio_file.own_disk_full()
    if full:
        say("STOP, before anything is copied:")
        say(f"  - {full}")
        sys.exit(2)

    job = backup_lock.job_running()
    mine = job is not None and str((job.get("private") or {}).get("pid")) == os.environ.get("STUDIO_BACKUP_JOB", "")
    other_job = job is not None and not mine
    if job is None and not os.environ.get("STUDIO_BACKUP_JOB") and backup_lock.job_starting() is not None:
        other_job = True
    if a.check:
        if other_job or backup_lock.running() is not None:
            say("STOP, before anything is copied:")
            say(f"  - {backup_lock.BUSY}")
            sys.exit(2)
    elif other_job or not backup_lock.take(a.source or a.session, a.name):
        say("STOP, before anything is copied:")
        say(f"  - {backup_lock.BUSY}")
        sys.exit(2)

    try:
        time.sleep(float(os.environ.get("STUDIO_NIGHT_PAUSE_FOR_TESTS") or 0) if not a.check else 0)
    except ValueError:
        pass
    if this_computer.WINDOWS and a.source:
        a.source = str(this_computer.drive_root(a.source))
    if a.source and not cards.answers(a.source):
        say("STOP, before anything is copied:")
        say(f"  - {cards.QUIET_CARD}")
        sys.exit(2)

    sf = studio_file.load()
    drives = sf.get("drives", {})
    saved_unused = None
    import second_copy as second_copy_rules
    if a.source and drives.get("second") and not second_copy_rules.REMEMBER_SECOND:
        if a.second is None and not drives.get("second_asked_each_time"):
            saved_unused = drives.get("second_label") or this_computer.drive_words(drives["second"]) or "a second drive"
        drives = dict(drives, second=None)
    dest_from_file = bool(a.source and not a.dest)
    second_from_file = bool(a.source and a.second is None and drives.get("second") and not a.no_second)
    if a.source and not a.dest:
        a.dest = drives.get("session")
    if dest_from_file and a.dest and not this_computer.WINDOWS:
        today = studio_file.drive_today(drives, "session")
        if today["state"] == "elsewhere" and today.get("path"):
            a.dest = (None if a.check else studio_file.follow_drive("session")) or today["path"]
            drives = dict(drives, session=a.dest)
            say(studio_file.OUR_WORDS["followed"].format(name=today.get("name") or "Your drive"))
    second_missed = None
    first_choice, found_before = None, False
    if a.source and a.second is None and drives.get("second") and not a.no_second:
        a.second = drives["second"]
        try:
            there = Path(this_computer.drive_root(a.second)).expanduser().is_dir()
        except OSError:
            there = False
        if not there and not studio_file.drive_moved(drives, "second"):
            second_missed = this_computer.drive_words(a.second) or drives.get("second_label") or "your second drive"
            a.second, second_from_file = None, False
    second_after = None
    if second_from_file and a.second and not studio_file.drive_moved(drives, "second"):
        second_after, a.second, second_from_file = a.second, None, False
    if a.source and not a.dest:
        got = studio_file.choose_defaults(write=False, source=a.source)
        if got["state"] == "would":
            back = backups_already_on(got["place"])
            if back:
                got = dict(got, place=back[0], where=f"in {back[1]}")
                found_before = True
            a.dest = first_choice = got["place"]
            say(f"First backup: your photos {'would ' if a.check else ''}go to {got['drive']}, {got['where']}.")
        elif got["state"] in ("ask-which", "ask-none", "ask-sure"):
            say("5. ONE QUESTION before the first backup: which drive. Nothing is copied and nothing is saved yet.")
            for ln in studio_file.ask_words(got["state"], got.get("drives", ()), got.get("skipped", ()), got.get("left_off", ())):
                say("  " + ln)
            sys.exit(5)
        else:
            say("STOP, before anything is copied:")
            say(f"  - {got.get('why') or 'I could not work out where your photos go.'}")
            sys.exit(2)
    auto_name = bool(a.source and not a.name)
    if a.source and not a.name:
        a.name = datetime.now().strftime("%A").lower() + " card"
    if this_computer.WINDOWS:
        for k in ("dest", "second"):
            if getattr(a, k):
                setattr(a, k, str(this_computer.drive_root(getattr(a, k))))

    fp = None
    if a.source and not a.session and not a.again:
        fp, held = cards.check(a.source, prefer=a.dest)
        if not held and a.dest and card_list_in_doubt():
            held = on_the_drive(a.source, a.dest, fp)
            if held and not a.check and held_backup(held["root"], held["studio"], card=a.source)[0] == "safe":
                note_card(a.source, held["studio"])
        if held and (Path(held["studio"]) / "settled.json").exists():
            verdict, detail = held_backup(held["root"], held["studio"], card=a.source)
            if verdict == "join":
                say(OUR_WORDS["join"])
                sys.exit(2)
            if verdict == "cant-tell":
                say(OUR_WORDS["cant_tell"])
                sys.exit(2)
            if verdict == "damaged":
                say(damaged_words(detail, (held["root"], held["studio"]), a.source))
                say("(To copy it again, run with --again.)")
                if not a.check:
                    run("report_page.py", held["studio"])
                say(f"Report: {Path(held['studio']) / 'report.html'}")
                sys.exit(0)
            if verdict == "gone":
                gone, total = detail
                say(f"This card was backed up on {held['when'][:10]}, but {gone_words(gone, total, held['root'])}. Copying the card again.")
                held = None
            elif part_missing(held["studio"]):
                held = None
        if held:
            root, held_studio = Path(held["root"]), Path(held["studio"])
            if (held_studio / "settled.json").exists():
                owed = second_owed(held_studio, second_after or a.second)
                say(f"{SAYS['already']}: {fp['count']:,} files backed up to {root} on {held['when'][:10]}."
                    + (OUR_WORDS["second_owed"] if owed else " Nothing to do."))
                say("(To copy it again anyway, run with --again.)")
                if owed:
                    second_now(held_studio, second_after or a.second, a.second_asked, a.check)
                say(f"Report: {held_studio / 'report.html'}")
                catch_up(held_studio, a.check)
                if a.open:
                    open_report(held_studio, held_studio)
                sys.exit(0)
            say(f"This card is already copied and verified, in {root}. Picking up where the backup left off.")
            say_keep(held_studio)
            if a.check:
                stop_without_pictures()
                return
            if held_studio.name != "_studio":
                finish_settle(held_studio, second_after or a.second, a.second_asked)
                return
            a.session = str(root)

    if a.session:
        session = Path(a.session).expanduser().resolve()
        if not (session / "_studio").exists():
            try:
                root, st = locate(session)
            except SystemExit:
                root, st = None, None
            if st is not None and (st / "settled.json").exists():
                say(f"{SAYS['settled']}: the shoots are in {root}.")
                say_keep(st)
                if second_owed(st, second_after or a.second) and not keep_card(st).get("line"):
                    second_now(st, second_after or a.second, a.second_asked, a.check)
                catch_up(st, a.check)
                if a.open:
                    open_report(st, st)
                return
    elif a.source and a.dest and a.name:
        asked = a.name
        clash = None
        if Path(a.source).is_dir():
            session, st, a.name, clash = folder_for(a.source, a.dest, a.date, a.name, auto_name, again=a.again)
        else:
            session, st = Path(a.dest).expanduser() / this_computer.safe_name(f"{a.date} {a.name.strip()}", limit=120), None
        if clash and clash.startswith((SAYS["cant_tell"], SAYS["join"])):
            say(clash)
            sys.exit(2)
        if clash:
            say("STOP, before anything is copied:")
            say(f"  - {clash}")
            sys.exit(2)
        if a.name != asked:
            first = Path(a.dest).expanduser() / this_computer.safe_name(f"{a.date} {asked.strip()}", limit=120)
            if first.exists() and not (first / "_studio").exists() and their_own_folder(first):
                say(OUR_WORDS["their_folder_auto"].format(folder=first.name, name=a.name))
            else:
                say(f"(Another card was backed up today as \"{asked}\", so this one is \"{a.name}\".)")
        if st is not None and not (st / "settled.json").exists():
            say(f"This card is already copied and verified, in {locate(st)[0]}. Picking up where the backup left off.")
            say_keep(st)
            if a.check:
                stop_without_pictures()
                return
            from backup import whole_records
            if whole_records(st):
                note_card(a.source, st)
            finish_settle(st, second_after or a.second, a.second_asked)
            return
        if st is not None:
            root = st.parent.parent
            from backup import whole_records
            verdict, detail = held_backup(root, st, card=a.source)
            if verdict == "join":
                say(OUR_WORDS["join"])
                sys.exit(2)
            if verdict == "damaged":
                if a.again:
                    say("STOP, before anything is copied:")
                    say(f"  - {damaged_words(detail, (root, st), a.source)} Give this copy its own name, like \"{a.name} 2\", and run it again.")
                    sys.exit(2)
                say(damaged_words(detail, (root, st), a.source))
                say("(To copy it again, run with --again.)")
                if a.open:
                    open_report(st, st)
                return
            whole = whole_records(st)
            not_whole = {} if whole else (read_or_stop(st / "manifest.json", missing={}) or {})
            if whole:
                listed = True if a.check else note_card(a.source, st)
                say(f"{SAYS['settled']}: the shoots are in {root}." + (" The card is in the ledger." if listed else ""))
            elif not_whole.get("unlisted"):
                kind = "_folder" if not_whole.get("source_kind") == "folder" else ""
                say(f"{SAYS['settled']}: the shoots are in {root}. {OUR_WORDS['unlisted_that_time' + kind]}")
                say(OUR_WORDS["unlisted" + kind])
                say("(To copy it again anyway, run with --again.)")
            elif not_whole.get("not_here"):
                say(f"{SAYS['settled']}: the shoots are in {root}. Some files in the folder were only in iCloud, so it is not marked as fully backed up.")
                say("(To copy it again anyway, run with --again.)")
            elif record_file.look(st / "manifest.json")[0] != "ok":
                say(OUR_WORDS["cant_tell"])
                sys.exit(2)
            else:
                say(f"{SAYS['settled']}: the shoots are in {root}. It was a sample of the card, so the card is not marked safe.")
            if second_owed(st, second_after or a.second):
                second_now(st, second_after or a.second, a.second_asked, a.check)
            catch_up(st, a.check)
            if a.open:
                open_report(st, st)
            return
    else:
        sys.exit("usage: --source [--dest --name], or --session <folder>")
    studio = session / "_studio"
    if a.session:
        stop_without_pictures()

    if a.source and not a.session:
        moved = [w for w in (studio_file.drive_moved(drives, "session") if dest_from_file else None,
                             studio_file.drive_moved(drives, "second") if second_from_file else None,
                             OUR_WORDS["only_a_folder"].format(drive=drives.get("session_label") or "Your photo drive")
                             if only_a_folder(drives, a.dest) else None) if w]
        if not moved and not a.by_time and Path(a.source).is_dir() and Path(a.dest).is_dir():
            from backup import onto_itself
            looks = studio_file.card_like_in_use(a.dest)
            if looks is not None and this_computer.drive_id(looks) and not onto_itself(Path(a.source), Path(a.dest), "the backup"):
                name = this_computer.drive_called(looks) or Path(looks).name
                say(OUR_WORDS["drive_question"])
                for ln in ("ASK is-this-the-drive",
                           f"Why: {studio_file.card_line(looks)}",
                           f'  "Should your photos go on {name}?"  [Yes, on {name}]  [No, I\'ll plug my drive in]',
                           f'Yes:  studio_file.py set --mine "{looks}"   and run the backup again. It is not asked again.',
                           "No: wait for them to say their drive is in, then  studio_file.py set --drive \"<that drive's path>\"   "
                           "and run the backup again. Ask nothing else."):
                    say("  " + ln)
                sys.exit(5)
        problems = moved or preflight(Path(a.source), Path(a.dest), Path(a.second) if a.second else None,
                                      as_folder=a.as_folder)
        if Path(a.source).is_dir() and not moved:
            why = another_card(studio, Path(a.source), a.name)
            if why:
                problems.append(why)
        if problems:
            say("STOP, before anything is copied:")
            for p in problems:
                say(f"  - {p}")
            sys.exit(2)
        if first_choice and not a.check:
            saved = studio_file.adopt(place=first_choice) if found_before else studio_file.choose_defaults(drive=first_choice, source=a.source)
            if saved["state"] not in ("chose", "set", "saved", "same"):
                say("STOP, before anything is copied:")
                say(f"  - {saved.get('why') or 'I could not save where your photos go.'}")
                sys.exit(2)
            drives = studio_file.load().get("drives", {})
        if not a.check:
            try:
                if same_place(drives.get("session"), a.dest):
                    studio_file.learn_drive_facts("session")
            except Exception:
                pass
        if a.check:
            say("PREFLIGHT OK: card readable, drive there with room to spare, Studio File set. You can walk away once it starts.")
            if second_after:
                say("NOTE: the second copy is made right after the backup itself, and never holds it up. Say nothing more.")
            if a.second and not a.second_asked:
                try:
                    line = second_copy_rules.in_reader(a.second)
                except Exception:
                    line = None
                if line:
                    say(f"NOTE: {line} Ask them. If they say yes, run the backup with --second-asked as well; without it the "
                        "backup is made and the second copy is not.")
            if second_missed:
                say(f"NOTE: the second drive ({second_missed}) is not plugged in, so this backup makes one copy. "
                    "Say nothing before the copy; the report says so afterwards, with its Make a second copy button.")
            if saved_unused:
                say(f"NOTE: a second drive ({saved_unused}) was saved for every backup. That is no longer done by itself: "
                    "a second copy is asked for each time, with Make a second copy on the report. Say nothing before the "
                    "copy; this backup's report says so once.")
            try:
                if studio_file.on_internal_disk(a.dest):
                    total, free = this_computer.disk(a.dest)
                    if free / max(total, 1) < 0.15:
                        say(f"NOTE: your shoots are on this computer's own disk and it is down to {free / 1e9:.0f} GB free. "
                            "An external drive would keep the photos safe if anything happens to the computer and give it room to breathe.")
            except Exception:
                pass
            return

    if a.second:
        second_after, a.second = second_after or a.second, None

    if not a.check:
        waiting_for_a_look(studio, a.source, over=True)

    manifest = studio / "manifest.json"
    done = False
    m = list_or_stop(manifest)
    if m is not None:
        done = not m.get("problems") and all(v.get("dest", {}).get("ok") for v in m.get("files", {}).values()) and bool(m.get("files"))
        if done and not m.get("finished") and not (studio / "sort-log.json").exists():
            done = False
        if done and a.source and Path(a.source).is_dir():
            from backup import inventory, not_copied
            card_files, _ = inventory(Path(a.source))
            if not_copied(m, Path(a.source), card_files, sampling=bool(a.sample)):
                done = False
            elif m.get("sample") and not a.sample:
                from backup import whole_records
                whole_records(studio)
    if not done:
        if not (a.source and a.dest and a.name):
            sys.exit(f"STOP: {session} is not fully backed up, and I need --source, --dest and --name to continue it.")
        if a.session:
            day = re.match(r"(\d{4}-\d\d-\d\d) (.+)$", session.name)
            if not day or this_computer.safe_name(session.name, limit=120) != session.name:
                sys.exit(f"STOP: {session} is not fully backed up, and I need --source, --dest and --name to continue it.")
            a.dest, a.date, a.name = str(session.parent), day.group(1), day.group(2)
        say("1. Copying and verifying")
        args = ["--source", a.source, "--dest", a.dest, "--name", a.name, "--date", a.date]
        if a.second:
            args += ["--second", a.second]
        if a.budget:
            args += ["--budget", a.budget]
        if a.sample:
            args += ["--sample", str(a.sample)]
        if a.as_folder:
            args += ["--as-folder"]
        if a.set_aside_differing:
            args += ["--set-aside-differing"]
        code = run("backup.py", *args)
        if second_missed and (studio / "manifest.json").exists():
            try:
                record_file.write_whole(studio / "second-missed.json",
                                        {"when": datetime.now().isoformat(timespec="seconds"), "drive": second_missed})
                say(f"   (the second drive, {second_missed}, was not plugged in: one copy for now, and the report says so)")
            except OSError:
                pass
        if code != 0:
            sys.exit(code)
    else:
        say("1. Already copied and verified")
    m = read_or_stop(manifest, missing={}) or {}
    unlisted = bool(m.get("unlisted"))
    if a.source:
        if m.get("sample"):
            say("   (a sample, so the card is NOT marked as backed up)")
        elif unlisted or m.get("not_here"):
            note_partly_read(studio, m)
            say(OUR_WORDS["unlisted_not_marked" + ("_folder" if m.get("source_kind") == "folder" else "")] if unlisted else
                "   (some files in that folder are only in iCloud, so it is not marked as fully backed up)")
        else:
            note_card(a.source, session)
    if saved_unused and (studio / "manifest.json").exists() and not (studio / "second-missed.json").exists():
        try:
            record_file.write_whole(studio / "second-missed.json",
                                    {"when": datetime.now().isoformat(timespec="seconds"), "drive": saved_unused, "asked_each_time": True,
                                     "words": second_copy_rules.OUR_WORDS["saved_unused"].format(drive=saved_unused)})
            fresh_sf = studio_file.load()
            fresh_sf.setdefault("drives", {})["second_asked_each_time"] = datetime.now().isoformat(timespec="seconds")
            studio_file.save(fresh_sf)
            say(f"   (a second drive, {saved_unused}, was saved for every backup; it is asked each time now, and the report says so once)")
        except Exception:
            pass
    if a.with_:
        if run("shoot_report.py", "link", a.with_, str(session)) not in (0, 2):
            say("   (could not link this card to the shoot's other cards; its report stands on its own)")

    mend_lists(studio, a.by_time)

    if not (studio / "index.json").exists():
        say("2. Indexing")
        code = run("index.py", session)
        if code != 0:
            sys.exit(2 if code == 2 else 1)
    else:
        say("2. Index is there")

    if not (studio / "previews").is_dir():
        run("previews.py", session, "--count", "12")

    regroup = a.by_time and not (studio / "shoots.json").exists() and not by_time_grouped(studio)
    if regroup or not fresh(studio / "groups.json", studio / "index.json"):
        say("3. Finding the shoots")
        extra = ["--across-midnight"] if a.by_time and not BY_TIME_NEW_DAY_SPLITS else []
        code = run("groups.py", session, "--gap", a.gap, *extra)
        if code != 0:
            sys.exit(2 if code == 2 else 1)
    else:
        say("3. Groups are there")
    if not fresh(studio / "groups-sheet.png", studio / "groups.json"):
        code = run("sheet.py", session)
        if code != 0:
            sys.exit(2 if code == 2 else 1)

    groups = groups_of(studio)
    if not a.by_time and not (studio / "clip-sheets.json").exists() and any(g.get("clips") and not g.get("photos") for g in groups):
        run("clips.py", "sheets", session)

    if any(g.get("clips") for g in groups) and this_computer.MAC and not clips.rotations_done(studio):
        say("3b. Turning sideways video clips upright in the backup")
        if run("clips.py", "rotate", session) != 0:
            run("report_page.py", session)
            sys.exit(1)

    if a.by_time and not (studio / "shoots.json").exists():
        made, used = by_time_shoots(session, studio, a.shoot_name)
        say(f"4. Shoots by time: {len(made)} (a new shoot wherever the camera was quiet for {BY_TIME_GAP_MIN // 60} hours)")
        if a.shoot_name and not used:
            say("   (the shoot name typed before the backup is kept for the naming afterwards: the card holds more than one shoot, or that name is taken)")
    if not (studio / "shoots.json").exists():
        say("\n4. NEEDS A LOOK. Read this image: " + str(studio / "groups-sheet.png"))
        say("   One row per group, in this order:")
        for i, g in enumerate(groups, 1):
            gap = f"after a {g['gap_before_min']} min gap" if g.get("gap_before_min") is not None else "first of the day"
            what = clips.words(g.get("photos", g["count"]), g.get("clips", 0))
            say(f"   {i:02d} {g['id']}  {g['start'][:16].replace('T', ' ')} to {g['end'][11:16]}  {what:>22}  {gap}")
        for line in clips.sheet_words(studio):
            say(line)
        if any(g.get("clips") for g in groups):
            say("   Some of these are video clips. On the first image, a row of clips shows one still from each clip (no picture on a PC without its add-on):")
            say("   clips shot the same day and place as photos belong to that shoot (behind the scenes). In a recap, say")
            say("   \"video clips\", never \"photos\" and never \"clips\" on its own, for video, and if a row shows no picture say only what the times tell you.")
        say("   Decide which rows are one shoot (same people, same place, same day) and write " + str(studio / "shoots.json") + ".")
        say("   The suggested name is the place or subject only (\"Black-sand beach\"); the date goes on by the folder naming, so never put it in the name:")
        say('   {"decided_by": "Claude, from the contact sheet", "shoots": [{"id": "s1", "suggested": "<place or subject, no date: the folder naming adds the date>",'
            ' "groups": ["g01", "g02"], "photos": 1234, "recap": "<two or three warm sentences about what is in it>", "why": "<one line>"}, ...]}')
        say("   Then run this command again.")
        waiting_for_a_look(studio, a.source or m.get("source"), fingerprint=fp)
        sys.exit(4)
    err = check_shoots(studio)
    if err and a.by_time and nothing_moved_yet(studio) and not record_file.cant_read(record_file.look(studio / "shoots.json")[0]) \
            and make_again(studio, "shoots.json"):
        by_time_shoots(session, studio, a.shoot_name)
        err = check_shoots(studio)
    if err and not nothing_moved_yet(studio) and record_file.cant_read(record_file.look(studio / "shoots.json")[0]):
        say("STOP, before going on:")
        say("  - " + OUR_WORDS["cant_read"].format(what="shoots.json"))
        sys.exit(2)
    if err:
        say(f"\n4. shoots.json needs fixing: {err}")
        if not a.by_time:
            waiting_for_a_look(studio, a.source or m.get("source"), fingerprint=fp)
        sys.exit(4)
    say("4. Shoots decided")

    index = read_or_stop(studio / "index.json", prev=False)
    if not isinstance(index, dict) or not isinstance(index.get("photos"), list):
        say("STOP, before going on:")
        say("  - " + OUR_WORDS["cant_read"].format(what="index.json"))
        sys.exit(2)
    state, sort_log = record_file.look(studio / "sort-log.json")
    lost = record_file.cant_read(state) or state == "missing" and record_file.prev_path(studio / "sort-log.json").exists()
    cut_off = lost or state == "ok" and (not sort_log.get("finished") or bool(sort_log.get("problems"))
                                         or sort_log.get("verified", 0) < len(sort_log.get("moves", [])))
    if cut_off or any(not p.get("original") for p in index["photos"] if p.get("taken")):
        say("5. Sorting into folders")
        if run("sort.py", session) != 0:
            run("report_page.py", session)
            sys.exit(1)
    else:
        say("5. Already sorted")

    say("6. Writing the report")
    if run("first_look.py", session) != 0 or run("report_page.py", session) != 0:
        sys.exit(1)

    if not a.no_peeks and not (a.by_time and not BY_TIME_PICKS) and not (studio / "sneak-peeks.json").exists():
        if record_file.look(studio / "peek-sheets.json")[0] in ("missing", "damaged"):
            say("6b. Thinning each shoot to its moments, for the first look")
            if run("peek_sheets.py", "make", studio) != 0:
                say("   (could not make the pages; going on without the first-look photos)")
        sheets, hidden = {}, []
        if record_file.look(studio / "peek-sheets.json")[0] not in ("missing", "damaged"):
            sheets = (read_or_stop(studio / "peek-sheets.json", prev=False) or {}).get("shoots") or {}
            hidden = [sh["name"] for sh in sheets.values() if not sh.get("moments") and sh.get("photos")]
            none = [sh["name"] for sh in sheets.values() if not sh.get("moments") and not sh.get("photos")]
            sheets = {sid: sh for sid, sh in sheets.items() if sh.get("moments")}
            if a.by_time and sheets:
                say("6b. Choosing six first-look photos per shoot, by script")
                if run("peek_sheets.py", "auto", studio) != 0:
                    say("   (the first-look photos could not be chosen; the report shows three previews per shoot instead)")
                sheets = {}
            if hidden:
                say(OUR_WORDS["cant_show"].format(names=", ".join(hidden)))
            if none and not sheets and not hidden:
                say("6b. No photos on this card, only video clips, so there are no first-look photos to pick.")
            elif none:
                say("6b. No first-look photos for " + ", ".join(none) + ": video clips only.")
        if sheets:
            say("\n6b. NEEDS THE PICKS. For each shoot, read its page(s) and choose six first-look photos by number:")
            for sid, sh in sheets.items():
                say(f"   {sid} {sh['name']}: {sh['moments']} moments on {len(sh['pages'])} page(s)")
                for pg in sh["pages"]:
                    say(f"      {pg}")
            say("   Pick six per shoot, in the order they will sit on the report: the hero first (a scroll-stopper that")
            say("   survives a square crop), two that set it off, three that keep changing (a wide, a medium, a close, a")
            say("   detail, a different look); no two neighbors alike; every one a frame they'd be glad to see.")
            say("   First, the close look: shortlist 10 to 16 per shoot from the pages, then")
            say("      python3 " + str(HERE / "peek_sheets.py") + " closer \"" + str(studio) + "\" s1=61,64,71,18,... s2=...")
            say("   and read the -close pages it writes (four per page, full size). On a Mac each photo carries the face")
            say("   check's words beside its number (red capitals are a fault: half-closed eyes, an open mouth). Drop those,")
            say("   and anything soft, awkward, cut off, or with crew in the frame. Choose the six from what is left.")
            say("   Then pick with one checked line per photo, saying what you saw of the eyes and the mouth (hero first):")
            say(f"      python3 {HERE / 'peek_sheets.py'} pick \"{studio}\" s1=14,3,27,9,41,18 s2=... --checked \"s1 14: eyes open to camera, mouth closed, sharp, nothing cut off\" ...")
            say("   A flagged photo is refused (the hero always); the pick says what to fix. Then run this command again.")
            waiting_for_a_look(studio, a.source or m.get("source"), fingerprint=fp)
            sys.exit(7)
    if (studio / "sneak-peeks.json").exists():
        say("6b. Making the first-look pictures for the report")
        if run("sneak_peeks.py", "--night", studio) not in (0, 2):
            say("   (the first-look pictures could not all be made; the report shows what there is)")
        run("first_look.py", session)
        run("report_page.py", session)

    say("7. Putting the shoots where they belong")
    code = run("settle.py", session)
    if code not in (0, 6):
        settle_ended_badly(code, session)
    if code == 0:
        root, studio = locate(session)
        session = studio
        run("first_look.py", studio)
        run("report_page.py", studio)
    if second_after:
        say("7b. The second copy")
        second_copy_after(session, second_after, asked=a.second_asked)
    try:
        second_copy_rules.follow_all()
    except Exception:
        pass
    listed = put_on_your_backups(studio)
    if unlisted:
        say(OUR_WORDS["unlisted_folder" if m.get("source_kind") == "folder" else "unlisted"])
    if a.set_aside_differing and m.get("moved_aside"):
        say(OUR_WORDS["set_aside_at"].format(place=studio / "set-aside"))
    if not listed:
        say(f"Report: {studio / 'report.html'}")
        sys.exit(1)
    not_safe_after_all(studio)
    say(f"\nDone. Report: {studio / 'report.html'}")
    if not a.by_time:
        say("Not on screen yet: show the report once, now that the first-look photos are in it.")


def open_report(session, studio):
    url_file = studio / "report-url.txt"
    url = None
    if url_file.exists():
        old = url_file.read_text(encoding="utf-8").strip()
        try:
            this_computer.open_local(old, timeout=1).read(1)
            url = old
        except Exception:
            url = None
    if not url:
        try:
            import fresh
            from serve_report import log_name
            log, before = fresh.start_server([sys.executable, str(HERE / "serve_report.py"), str(session)], log_name(studio))
            for _ in range(30):
                time.sleep(0.1)
                text = fresh.log_since(log, before)
                hit = [ln for ln in text.splitlines() if "http://" in ln]
                if hit:
                    url = hit[-1].split("http://", 1)[1].split()[0]
                    url = "http://" + url
                    break
        except Exception:
            url = None
    if url:
        url_file.write_text(url, encoding="utf-8")
    target = url or str(studio / "report.html")
    if this_computer.WINDOWS:
        try:
            os.startfile(target)
        except OSError as e:
            say(f"(could not open it: {e})")
    else:
        opener = {"darwin": ["open"], "linux": ["xdg-open"]}.get(sys.platform)
        if opener:
            subprocess.run([*opener, target], check=False)
    say(f"Report on screen: {target}")


if __name__ == "__main__":
    main()
