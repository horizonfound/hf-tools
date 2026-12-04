#!/usr/bin/env python3
"""Just one video: the review's findings (Nov 30), one check or more per finding, each seen to fail without its fix.

    /usr/bin/lockf -t 5400 <the lanes' chrome.lock> python3 tests/guard.py 3000 python3 tests/one_video_fixes_check.py [--port 9970] [--work <a folder to keep>] [--no-chrome]

On the pretend Assistant tests/home_v28_check.py builds (a scratch STUDIO_HOME, pretend kits, pretend videos; nothing
of the real ~/.studio, no real kit, no window on the screen):
  the files
  * a run is tied to ITS folder: the single post put in the Trash, another video of the same file name taking the
    name, the first picked again -> a single post of its own with its own video, never "back" to the other's;
  * the same, cut off between the log and the folder: never copied into the other video's single post;
  * "already in" needs the copy there to be the size the log noted, not only a file of that name;
  * a log that can't be read is never taken for an empty one: unreadable stops with nothing written; damaged is kept
    aside and the version before carries on (a video picked again goes back, no second single post);
  * a link is followed before any check: a link named .mov to a pdf is refused; a link to a video already in Your
    Content is refused;
  the pages
  * a single post's own post kit page shows only what it has (its Reels card): no Carousel or Stories card, no
    Photos button, no photo-search line; the designers and the pickers never say "say make posts from this shoot";
  * photos put into a single post's Photos folder are numbered on the page's own poll, and then everything opens;
  * `reel_page.py open` prints the page for a single post; `design.py open` and `arrange.py open` say plainly that
    there are no photos;
  * its reel in the posting queue brings no carousel that can never exist;
  * (Chrome) on its talking page "The Assistant places them" is not offered while there is no photo.
  the review of the joined version 11
  * a single post's Reels card and reel chooser speak of one video (two kinds, nothing to pick), and the card says
    where its talking reel stands; `talking_rec.py photos` prints no sheet command for a post with no photos;
  * (Chrome) "The Assistant places them" means photos and videos: offered on a single post once a video is in its
    Footage folder, in words about videos; both on a shoot with both; her lines where there are only photos.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only; a Mac.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import home_v28_check as v28  # noqa: E402
import one_video_check as ov  # noqa: E402

SCRIPTS = ov.SCRIPTS
A, B = v28.A, v28.B
names, sha, run, pretend_video, log_of, rec_of, skip = ov.names, ov.sha, ov.run, ov.pretend_video, ov.log_of, ov.rec_of, ov.skip
JSON = ov.JSON


def script(w, name, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / name)] + [str(a) for a in args], env=w.env, capture_output=True, text=True, timeout=300)


def files(folder):
    return sorted(p.name for p in Path(folder).iterdir() if not p.name.startswith(".")) if Path(folder).is_dir() else None


# ---------- the files ----------

def check_same_name(w):
    """Finding 1: a run was matched to a folder by its name alone."""
    p = pretend_video(w.work / "vids" / "p", "IMG_7.MOV", size=5000, seed=b"p")
    q = pretend_video(w.work / "vids" / "q", "IMG_7.MOV", size=6000, seed=b"q")
    r = run(w.env, p, "clip")
    case("a single post from p/IMG_7.MOV", r.returncode == 0 and sha(w.content / "IMG_7" / "Footage" / "IMG_7.MOV") == sha(p), r.stdout[-200:])
    (w.content / "IMG_7").rename(w.work / "trashed IMG_7")            # put in the Trash by hand: the only way to remove one
    r = run(w.env, q, "clip")
    case("its folder gone, another IMG_7.MOV takes the free name", r.returncode == 0 and sha(w.content / "IMG_7" / "Footage" / "IMG_7.MOV") == sha(q), r.stdout[-200:])
    r = run(w.env, p, "clip")
    mine = w.content / "IMG_7 2" / "Footage" / "IMG_7.MOV"
    case("the first video picked again: NOT \"going back\" to the other video's single post; a single post of its own, with its own video",
         r.returncode == 0 and "going back" not in r.stdout and mine.is_file() and sha(mine) == sha(p), (r.stdout[-300:], names(w)))
    case("... and the other video's single post holds only its own video", files(w.content / "IMG_7" / "Footage") == ["IMG_7.MOV"]
         and sha(w.content / "IMG_7" / "Footage" / "IMG_7.MOV") == sha(q), files(w.content / "IMG_7" / "Footage"))
    r = run(w.env, p, "clip")
    case("... picked once more it does go back to its own (the run's id is in the folder's mark and its record)",
         r.returncode == 0 and "\"IMG_7 2\" before: going back" in r.stdout and "IMG_7 3" not in names(w)
         and isinstance(rec_of(w.content / "IMG_7 2").get("run"), str)
         and (w.content / "IMG_7 2" / ".kit" / "single-post").read_text(encoding="utf-8").strip() == rec_of(w.content / "IMG_7 2")["run"], r.stdout[-300:])

    # "already in" by the copy's size, not only its name
    v = pretend_video(w.work / "vids", "Sized.mov", size=7000)
    run(w.env, v, "clip")
    copy = w.content / "Sized" / "Footage" / "Sized.mov"
    copy.rename(w.work / "the first Sized copy.mov")                  # the copy leaves, and a different file has its name
    copy.write_bytes(b"something else under that name")
    other = sha(copy)
    r = run(w.env, v, "clip")
    got = [f for f in (files(copy.parent) or []) if sha(copy.parent / f) == sha(v)]
    case("a different file under the copy's name is not taken for the video: the video comes in again beside it, nothing written over",
         r.returncode == 0 and sha(copy) == other and got == ["Sized (2).mov"], (r.stdout[-300:], files(copy.parent)))


def check_cut_off(w):
    """Finding 2: the plan logged, the run killed before the folder was made, the name then taken by another video."""
    a = pretend_video(w.work / "vids" / "a", "IMG_0001.MOV", size=5000, seed=b"a")
    b = pretend_video(w.work / "vids" / "b", "IMG_0001.MOV", size=6000, seed=b"b")
    driver = ("import os, sys; sys.path.insert(0, sys.argv[1]); import one_video\n"
              "real = one_video.write_log\n"
              "def cut(h, log):\n    real(h, log); os._exit(9)\n"
              "one_video.write_log = cut\none_video.make(sys.argv[2], 'clip')\n")
    r = subprocess.run([sys.executable, "-c", driver, str(SCRIPTS), str(a)], env=w.env, capture_output=True, text=True, timeout=120)
    case("the run is killed right after the log's first write: the plan is in the log, no folder of that name yet",
         r.returncode == 9 and log_of(w)["runs"][-1]["picked"] == "IMG_0001.MOV" and "IMG_0001" not in names(w), (r.returncode, r.stderr[-200:], names(w)))
    r = run(w.env, b, "clip")
    case("another IMG_0001.MOV takes the name", r.returncode == 0 and sha(w.content / "IMG_0001" / "Footage" / "IMG_0001.MOV") == sha(b), r.stdout[-200:])
    r = run(w.env, a, "clip")
    case("the first one picked again is never copied into the other video's single post",
         r.returncode == 0 and files(w.content / "IMG_0001" / "Footage") == ["IMG_0001.MOV"]
         and sha(w.content / "IMG_0001" / "Footage" / "IMG_0001.MOV") == sha(b), (r.stdout[-300:], files(w.content / "IMG_0001" / "Footage")))
    case("... it has a single post of its own", (w.content / "IMG_0001 2" / "Footage" / "IMG_0001.MOV").is_file()
         and sha(w.content / "IMG_0001 2" / "Footage" / "IMG_0001.MOV") == sha(a), names(w))
    case("a folder being made never shows under its name without its mark: nothing half-made is left among the shoots",
         all((w.content / n / ".kit" / "kit.json").is_file() for n in names(w)), names(w))


def check_log(w):
    """Finding 3: a log that can't be read was taken for an empty one and written over."""
    log = w.assistant / ".studio" / "one-videos.json"
    prev = log.with_name("one-videos.prev.json")
    v = pretend_video(w.work / "vids", "Logged.mp4", size=4000)
    r = run(w.env, v, "clip")
    n0 = names(w)
    runs0 = len(log_of(w)["runs"])
    try:
        was = json.loads(prev.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        was = None
    case("the log as it was before the newest write is kept beside it", r.returncode == 0 and isinstance(was, dict) and len(was.get("runs", [])) == runs0, prev.exists())

    kept = log.read_bytes()
    os.chmod(str(log), 0)
    try:
        r = run(w.env, pretend_video(w.work / "vids", "While unread.mp4", size=4000), "clip")
    finally:
        os.chmod(str(log), 0o644)
    case("a log that is there and can't be read right now: the run stops in plain words, nothing made, the log as it was",
         r.returncode == 1 and "can't read my own notes" in r.stdout and names(w) == n0 and log.read_bytes() == kept, (r.returncode, r.stdout[-300:]))

    log.write_text('{"runs": [ broken', encoding="utf-8")
    r = run(w.env, v, "clip")
    aside = [p for p in (w.assistant / ".studio").iterdir() if p.name.startswith("one-videos.damaged-")]
    case("a damaged log: the earlier runs are not forgotten; the video picked again goes back, no second single post",
         r.returncode == 0 and "going back" in r.stdout and names(w) == n0 and len(log_of(w)["runs"]) == runs0, (r.stdout[-300:], names(w), len(log_of(w)["runs"])))
    case("... and the damaged file is kept aside, as it was", len(aside) == 1 and aside[0].read_text(encoding="utf-8") == '{"runs": [ broken', [p.name for p in aside])
    log.write_bytes(b"")
    r = run(w.env, v, "clip")
    case("an empty log file is a damaged one too, never \"no runs\"", r.returncode == 0 and "going back" in r.stdout and names(w) == n0
         and len(log_of(w)["runs"]) == runs0, r.stdout[-300:])


def check_links(w):
    """Finding 4: the checks were made on the link as picked, the copy from what it points at."""
    n0 = names(w)
    runs0 = len(log_of(w)["runs"])
    other = w.work / "other"
    other.mkdir(exist_ok=True)
    (other / "secret.pdf").write_bytes(b"%PDF-1.4 not a video at all" * 50)
    link = w.work / "vids" / "holiday.mov"
    os.symlink(str(other / "secret.pdf"), str(link))
    r = run(w.env, link, "clip")
    case("a link named holiday.mov that points at a pdf: refused as not a video, nothing copied",
         r.returncode == 1 and "isn't a video I can use" in r.stdout and names(w) == n0 and len(log_of(w)["runs"]) == runs0, (r.stdout[-300:], names(w)))
    inside = pretend_video(w.content / A / "Talking", "talk.mov", size=3000)
    link2 = w.work / "vids" / "again.mov"
    os.symlink(str(inside), str(link2))
    r = run(w.env, link2, "clip")
    case("a link that points at a video already in Your Content: refused (it has a home), nothing copied",
         r.returncode == 1 and "already in your Assistant folder" in r.stdout and names(w) == n0 and len(log_of(w)["runs"]) == runs0, (r.stdout[-300:], names(w)))
    inside.unlink()                                 # the test's own file, put there a moment ago
    (w.content / A / "Talking").rmdir()
    real = pretend_video(other, "Real one.mov", size=3000)
    link3 = w.work / "vids" / "shortcut.mov"
    os.symlink(str(real), str(link3))
    r = run(w.env, link3, "clip")
    case("a link to a real video elsewhere still works: the video itself is copied, under its own name",
         r.returncode == 0 and sha(w.content / "Real one" / "Footage" / "Real one.mov") == sha(real), r.stdout[-300:])


# ---------- the pages ----------

def page(w, path):
    code, raw = w.http("GET", path)
    return code, raw.decode("utf-8", "replace")


def check_kit_page(w, clip, talk):
    for kit in (clip, talk):
        q = quote(kit)
        code, html_ = page(w, "/content/%s/Post%%20kit.html" % q)
        case("\"%s\": its post kit page has its Reels card and nothing that needs photos (no Carousel or Stories card, no designer link)" % kit,
             code == 200 and "data-piece='reel'" in html_ and "data-piece='carousel'" not in html_ and "data-piece='stories'" not in html_
             and "/design.html" not in html_, code)
        case("... no Photos folder button, no \"Describe my photos\", and not \"post this shoot\"",
             "data-sub='Photos'" not in html_ and "Describe my photos" not in html_ and "Everything you need to post this shoot" not in html_
             and "Everything you need to post this one video." in html_)
        for path in ("/design.html?kit=" + q, "/design.html?kit=%s&kind=stories" % q, "/arrange.html?kit=%s&piece=reel" % q, "/arrange.html?kit=%s&piece=carousel" % q):
            code, html_ = page(w, path)
            case("... %s never sends them to the chat: it says there are no photos to lay out" % path.split("?")[0].strip("/") + (" (stories)" if "stories" in path else ""),
                 "make posts from this shoot" not in html_ and "one video and has no photos yet" in html_, html_[-300:])
    code, html_ = page(w, "/content/%s/Post%%20kit.html" % quote(A))
    case("an ordinary shoot's post kit page is as it was: three cards, the Photos button",
         all(("data-piece='%s'" % x) in html_ for x in ("reel", "carousel", "stories")) and "data-sub='Photos'" in html_ and "Everything you need to post this one video." not in html_)
    code, html_ = page(w, "/design.html?kit=No%20such%20kit")
    case("... and a designer for a shoot that isn't there says what it always said", "one video and has no photos yet" not in html_)


PUT = ("import sys; sys.path.insert(0, sys.argv[1]); from pathlib import Path; import talking_rec as TR\n"
       "kit = Path(sys.argv[2]); v = sorted(p for p in (kit / 'Talking').iterdir() if not p.name.startswith('.'))[0]\n"
       "words = [{'w': w_, 'start': i * 0.5, 'end': i * 0.5 + 0.4, 'conf': 1} for i, w_ in enumerate('it backs up your photos and then it sorts them'.split())]\n"
       "TR.put_words(kit, v.name, TR._key_of(v), words, info={'dur': 5.0, 'w': 320, 'h': 240})\n"
       "if len(sys.argv) > 3: TR.note_made(kit, sys.argv[3])\n")


def put_script(w, kit, made=None):
    """A pretend script on a kit's talking video (no transcriber), and, with `made`, a talking reel noted as made."""
    return subprocess.run([sys.executable, "-c", PUT, str(SCRIPTS), str(w.content / kit)] + ([made] if made else []),
                          env=w.env, capture_output=True, text=True, timeout=120)


def check_single_words(w, bare, cut, clip, with_photo):
    """The review of the joined version 11 (Nov 30): a single post's own post kit page and reel chooser spoke as if
    it were a shoot with photos; `photos` printed a sheet command that stops on a single post."""
    code, html_ = page(w, "/content/%s/Post%%20kit.html" % quote(bare))
    case("a single post's Reels card speaks of this one video: not \"from this shoot\", not four kinds, nothing about picking reel photos",
         code == 200 and "Make a reel from this one video: talking to camera, or B-roll." in html_ and "Create as many reels as you like" not in html_
         and "behind the scenes, just photos" not in html_ and "picked the reel photos yet" not in html_ and "no photos to pick" in html_, code)
    case("... with no talking reel yet it says Not made yet", "Not made yet" in html_ and "Your talking reel" not in html_)
    r = put_script(w, cut)
    code, html_ = page(w, "/content/%s/Post%%20kit.html" % quote(cut))
    case("... once its talking reel is cut, the card says so (never a bare \"Not made yet\")",
         r.returncode == 0 and "Your talking reel is cut and on its page. Not made in CapCut yet." in html_, (r.stderr[-300:], code))
    r = put_script(w, cut, "Bare talk talking reel")
    code, html_ = page(w, "/content/%s/Post%%20kit.html" % quote(cut))
    case("... and once it is made in CapCut, the card names the project", r.returncode == 0 and "Your talking reel, in CapCut:" in html_
         and "<b>Bare talk talking reel</b>" in html_ and "Not made in CapCut yet" not in html_, r.stderr[-300:])
    code, html_ = page(w, "/content/%s/Post%%20kit.html" % quote(A))
    case("an ordinary shoot's Reels card is hers, word for word", "Create as many reels as you like from this shoot" in html_
         and "this one video" not in html_ and "Your talking reel" not in html_)
    for kit in (bare, clip):
        q = quote(kit)
        code, html_ = page(w, "/reel.html?kit=" + q)
        case("\"%s\": its reel chooser offers only what one video can be (Talking to camera, B-roll) and says why" % kit,
             code == 200 and "id='kTalk'" in html_ and "id='kBroll'" in html_ and "id='kPhotos'" not in html_ and "id='kBts'" not in html_
             and "id='singleSay'" in html_ and "This post is one video with no photos" in html_ and "This is where you create the reels for this shoot" not in html_, code)
        for kind in ("photos", "bts"):
            code, html_ = page(w, "/reel.html?kit=%s&kind=%s" % (q, kind))
            case("... its %s address leads back to that chooser, never a whole page about photos it has not got" % kind,
                 code == 200 and "id='chooser'" in html_ and "id='singleSay'" in html_ and "Put your photos in order" not in html_
                 and "Your finished photos, cut on the beat" not in html_, code)
    code, html_ = page(w, "/reel.html?kit=%s&kind=broll" % quote(clip))
    case("... its B-roll page still opens", code == 200 and "id='chooser'" not in html_ and len(html_) > 50000, (code, len(html_)))
    code, html_ = page(w, "/reel.html?kit=" + quote(A))
    case("an ordinary shoot's chooser is as it was: four kinds, her line", all(("id='%s'" % k) in html_ for k in ("kBts", "kPhotos", "kTalk", "kBroll"))
         and "id='singleSay'" not in html_ and "This is where you create the reels for this shoot" in html_)
    # the chat's `photos` on a single post: no sheet command (kit.py sheet stops on an empty Photos folder)
    r = script(w, "talking_rec.py", "photos", cut)
    case("`talking_rec.py photos` on a single post prints no sheet command: it says there are no photos and to place videos only",
         r.returncode == 0 and 'kit.py" sheet' not in r.stdout and "This post has no photos" in r.stdout and "Videos too" in r.stdout,
         (r.returncode, r.stdout[-500:], r.stderr[-200:]))


def check_single_words_after_photo(w, with_photo):
    code, html_ = page(w, "/reel.html?kit=" + quote(with_photo))
    case("a single post that has a photo: its chooser offers all four kinds, like any shoot",
         all(("id='%s'" % k) in html_ for k in ("kBts", "kPhotos", "kTalk", "kBroll")) and "id='singleSay'" not in html_, code)
    r = put_script(w, with_photo)
    r2 = script(w, "talking_rec.py", "photos", with_photo)
    case("... and `photos` prints its sheet command, as for any shoot", r.returncode == 0 and r2.returncode == 0 and 'kit.py" sheet' in r2.stdout
         and "This post has no photos" not in r2.stdout, (r.stderr[-200:], r2.stdout[-300:]))


def check_open_commands(w, clip, talk):
    code, _ = w.http("GET", "/home")
    if code != 200:
        case("the test's own page server is up before any `open` is run", False, code)
        return
    r = script(w, "reel_page.py", "open", clip)
    case("`reel_page.py open` on a single post prints its page (on the test's own server), with no STOP", r.returncode == 0 and "STOP" not in r.stdout
         and ("http://127.0.0.1:%d/reel.html?kit=" % w.port) + quote(clip) in r.stdout and "one video and no photos" in r.stdout, (r.returncode, r.stdout[-400:], r.stderr[-200:]))
    for name, args in (("design.py", ["open", clip]), ("arrange.py", ["open", clip, "--piece", "carousel"])):
        r = script(w, name, *args)
        case("`%s open` on a single post with no photo: one plain line, never \"couldn't number this shoot's photos\"" % name,
             r.returncode == 1 and "one video and has no photos yet" in r.stdout and "couldn't number" not in r.stdout and "no photos in /" not in r.stdout,
             (r.returncode, r.stdout[-400:], r.stderr[-300:]))
    sheet = json.loads((w.content / clip / ".kit" / "sheet.json").read_text(encoding="utf-8"))
    case("... and its empty numbered list is as it was", sheet.get("photos") == [], sheet)


def check_queue(w, clip):
    kit = w.content / clip
    r = script(w, "kit.py", "reel-made", clip, "--project", clip + " reel")
    code, raw = w.http("POST", "/words-queue", raw=json.dumps({"kit": clip, "piece": "reel"}).encode("utf-8"), headers=JSON)
    try:
        d = json.loads(raw.decode("utf-8"))
    except ValueError:
        d = {}
    posting = json.loads((w.home / "posting.json").read_text(encoding="utf-8")) if (w.home / "posting.json").is_file() else {"pieces": []}
    mine = [x for x in posting["pieces"] if isinstance(x, dict) and x.get("kit") == str(kit)]
    case("a single post's reel goes into the posting queue", r.returncode == 0 and code == 200 and d.get("ok") and [x["kind"] for x in mine if x["id"].endswith("-reel")] == ["reel"],
         (r.stdout[-200:], code, str(d)[:200]))
    case("... and no carousel that can never exist comes with it", not [x for x in mine if x["id"].endswith("-carousel")], [x["id"] for x in mine])
    code, html_ = page(w, "/posting.html")
    case("... the posting page never says to ask the Assistant for that carousel", (clip + " carousel") not in html_, code)
    r = script(w, "posting_queue.py", "add", "--kit", clip)
    case("... nor does the chat's own add", r.returncode == 0 and "carousel" not in r.stdout, r.stdout[-300:])
    r = script(w, "posting_queue.py", "add", "--kit", A)
    case("an ordinary shoot still gets its carousel piece", r.returncode == 0 and "carousel" in r.stdout, r.stdout[-300:])


def check_photos_arrive(w, talk):
    kit = w.content / talk
    q = quote(talk)
    jpg = next(p for p in sorted((w.content / A / "Photos").iterdir()) if p.suffix.lower() == ".jpg")
    dst = kit / "Photos" / "added.jpg"
    shutil.copy2(str(jpg), str(dst))
    old = time.time() - 60
    os.utime(str(dst), (old, old))                  # settled: not a photo still being copied in
    total = None
    end = time.time() + 40
    while time.time() < end:
        code, d = w.get_json("/reel-state?kit=" + q)
        total = (d or {}).get("total")
        if total == 1:
            break
        time.sleep(1.5)
    sheet = json.loads((kit / ".kit" / "sheet.json").read_text(encoding="utf-8"))
    case("a photo put into a single post's Photos folder is numbered on the page's own poll",
         total == 1 and [x.get("n") for x in sheet.get("photos", [])] == [1], (total, str(sheet)[:200]))
    code, html_ = page(w, "/design.html?kit=" + q)
    case("... the designer then opens for it", code == 200 and "no photos yet" not in html_ and "isn't ready" not in html_ and len(html_) > 50000, (code, len(html_)))
    code, html_ = page(w, "/content/%s/Post%%20kit.html" % q)
    case("... and its post kit page shows the Carousel and Stories cards and the Photos button, now that it has a photo",
         all(("data-piece='%s'" % x) in html_ for x in ("reel", "carousel", "stories")) and "data-sub='Photos'" in html_)
    return dst


def who_state(c):
    # v37: her line to copy is kept in the page inside a hidden box, so "shown" is whether it has any box on screen
    # (a child of a hidden parent still computes its own display), and the option's own state is read too
    return c.js("(function(){var a=document.getElementById('whoAsst'),m=document.getElementById('whoMe'),p=document.getElementById('placeAsk');"
                "return {asst: getComputedStyle(a).display !== 'none' && !a.disabled, me: getComputedStyle(m).display !== 'none', "
                "ask: p.getClientRects().length > 0, on: a.getAttribute('aria-pressed') === 'true'};})()")


def who_words(c):
    return c.js("({say: document.getElementById('whoAsstSay').textContent, line: document.getElementById('placeLine').textContent, "
                "ask: document.getElementById('placeSay').textContent})")


# v37: her approved mock-up of Dec 2 rebuilt step 1. "Cuts and visuals" has one small line, hers, about photos AND videos,
# whatever the post holds; no line to copy is shown (the page places them itself once the script is ready); and a single
# post always has it, since a single post draws from the library. Her words, word for word:
VIS_SAY = "It cuts it, then puts your photos and videos with what you say. You can swap any of them after."   # v37
VIS_NONE = "Add photos or videos to this post first, then the Assistant can place them."                      # v37


def press_asst(c):
    """v37: a press chooses "Cuts and visuals" (pressing it again keeps it chosen); wait until the page says so."""
    c.js("document.getElementById('whoAsst').click()")
    try:
        c.wait_for("document.getElementById('whoAsst').getAttribute('aria-pressed') === 'true'", 10)
    except chrome_drive.Timeout:
        pass


def check_places_videos(c, w, single, shoot):
    """Her v33, section 3: "The Assistant places them" means photos and videos. v37 (her mock-up of Dec 2): one option,
    "Cuts and visuals", with her one line about photos and videos, offered wherever there is anything to place (a single
    post always: it draws from the library), and no line to copy on the page."""
    pretend_video(w.content / single / "Footage", "the backup clip.mov", size=7000, seed=b"f1")
    c.open(w.url("/talking.html?kit=" + quote(single)))
    try:
        c.wait_for("!document.getElementById('whoAsst').disabled && document.getElementById('vids')", 30)
    except chrome_drive.Timeout:
        pass
    s = who_state(c)
    case("a single post with a video in its Footage folder and no photos: \"The Assistant places them\" IS offered", s["asst"] and s["me"], s)
    press_asst(c)
    t, s = who_words(c), who_state(c)
    case("... and pressed, it is chosen, says her one line (photos and videos), and shows no line to copy",   # v37
         s["on"] and not s["ask"] and t["say"] == VIS_SAY, (s, t))
    pretend_video(w.content / shoot / "Footage", "the queue clip.mov", size=7000, seed=b"f2")
    (w.content / shoot / "Talking").mkdir(exist_ok=True)
    c.open(w.url("/talking.html?kit=" + quote(shoot)))
    try:
        c.wait_for("window.Talk && Talk.ST && (Talk.ST.footage || 0) > 0", 30)
    except chrome_drive.Timeout:
        pass
    s, t = who_state(c), who_words(c)
    case("a shoot with photos AND Footage videos: the option is offered and means both, in her words, with no line to copy",   # v37
         s["asst"] and not s["ask"] and t["say"] == VIS_SAY, (s, t))
    for f in (w.content / shoot / "Footage").iterdir():
        if f.name == "the queue clip.mov":
            f.rename(w.work / "the queue clip, taken back out.mov")
    try:
        c.wait_for("window.Talk && Talk.ST && Talk.ST.photos && !(Talk.ST.footage || 0)", 30)
    except chrome_drive.Timeout:
        pass
    press_asst(c)
    s, t = who_state(c), who_words(c)
    case("a shoot with photos and no Footage video: her line, word for word, chosen when pressed, no line to copy",   # v37
         s["asst"] and s["on"] and not s["ask"] and t["say"] == VIS_SAY, (s, t))


def check_browser(c, w, single, with_photo):
    c.open(w.url("/talking.html?kit=" + quote(single)))
    try:
        c.wait_for("document.getElementById('whoAsst').disabled", 30)     # v37: the option stays on the page, greyed
    except chrome_drive.Timeout:
        pass
    time.sleep(1.0)
    s = who_state(c)
    # v37 (her mock-up of Dec 2): "Cuts and visuals" stays on the page but can't be pressed while there is nothing to
    # place, and says her line for that; "Just the cuts" is still offered; no line to copy is ever shown
    case("a single post with no photo: \"Cuts and visuals\" (The Assistant places them) is not offered on its talking page, "
         "\"Just the cuts\" still is, and no line to copy",
         s == {"asst": False, "me": True, "ask": False, "on": False}
         and c.js("document.getElementById('whoAsstSay').textContent") == VIS_NONE, (s, c.js("document.getElementById('whoAsstSay').textContent")))
    body = c.js("document.body.innerText")
    case("... and no line to copy asks the Assistant to place photos it has not got", "place the photos" not in body.lower(), body[:200])
    errs = c.js("window.__errs || []")
    c.open(w.url("/talking.html?kit=" + quote(with_photo)))
    try:
        c.wait_for("document.getElementById('vids') && document.getElementById('vids').children.length > 0", 30)
    except chrome_drive.Timeout:
        pass
    time.sleep(2.0)
    s = who_state(c)
    case("a single post that has a photo, like any shoot: the choice is offered", s["asst"] and s["me"], s)
    press_asst(c)
    s = who_state(c)
    case("... and pressed, it is chosen; the page places them itself, so no line to copy shows (v37)", s["on"] and not s["ask"], s)
    c.open(w.url("/content/%s/Post%%20kit.html" % quote(single)))
    time.sleep(1.5)
    s = c.js("({cards: [...document.querySelectorAll('#pieces .piece')].map(function(a){return a.dataset.piece}), "
             "text: document.body.innerText})")
    case("the single post's post kit page, drawn: one card (Reels), nothing about a carousel, stories or \"isn't ready\"",
         s["cards"] == ["reel"] and "Design my carousel" not in s["text"] and "Make my stories" not in s["text"], (s["cards"], s["text"][:300]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder under /private/tmp for this run, kept afterwards")
    ap.add_argument("--port", type=int, default=9970)
    ap.add_argument("--no-chrome", action="store_true")
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS or p in (8790, 8791, 8792, 8799) for p in range(a.port, a.port + 20)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    if os.name == "nt" or not shutil.which("sips"):
        skip("the pretend kits are drawn with the Mac's own sips: nothing here runs on this computer")
        return 0
    keep = bool(a.work)
    base = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="one-video-fixes-", dir="/private/tmp")).resolve()
    work = base / time.strftime("run-%H%M%S")
    w = v28.World(work, a.port)
    extra = dict(STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none", REMINDERS_BACKEND="none",
                 STUDIO_FOLDERS_FOR_TESTS=str(work / "folders"), STUDIO_TRASH_FOR_TESTS=str(work / "trash"))
    w.env.update(extra)
    w.env.pop("STUDIO_PICK_FILE_FOR_TESTS", None)
    os.environ.update(STUDIO_HOME=str(w.home), STUDIO_TODAY=v28.TODAY, ASSISTANT_TEST_OPEN="front", FACES_PRETEND=str(w.pretend), **extra)
    try:
        w.build()
        for k in (A, B):
            w.previews(k)
        case("the test's own scratch home, never the real one", ".studio" not in str(w.home) and str(w.home).startswith("/private/tmp"))
        group("a run is tied to its own folder", check_same_name, w)
        group("cut off between the log and the folder", check_cut_off, w)
        group("a log that can't be read", check_log, w)
        group("a link is followed first", check_links, w)
        clip = pretend_video(w.work / "vids", "Quick clip.mov", size=9000)
        talk = pretend_video(w.work / "vids", "My talk.mov", size=9000)
        bare = pretend_video(w.work / "vids", "Bare talk.mov", size=9000)
        ok = run(w.env, clip, "clip").returncode == 0 and run(w.env, talk, "talking").returncode == 0 and run(w.env, bare, "talking").returncode == 0
        for n in ("Cut talk", "Video talk"):
            ok = ok and run(w.env, pretend_video(w.work / "vids", n + ".mov", size=9000), "talking").returncode == 0
        case("five single posts for the pages", ok and all(n in names(w) for n in ("Quick clip", "My talk", "Bare talk", "Cut talk", "Video talk")), names(w))
        w.posting(pieces=[])                        # a plain empty queue (the pretend one holds odd records on purpose)
        w.start()
        # only with the test's own page server up: `open` then finds it, and never starts one on a person's port
        group("the chat's open commands", check_open_commands, w, "Quick clip", "My talk")
        group("a single post's own post kit page", check_kit_page, w, "Quick clip", "My talk")
        group("its reel in the posting queue", check_queue, w, "Quick clip")
        group("a single post in its own words (the review of the joined build)", check_single_words, w, "Bare talk", "Cut talk", "Quick clip", "My talk")
        group("photos added to a single post", check_photos_arrive, w, "My talk")
        group("... and then it is a post kit like any other", check_single_words_after_photo, w, "My talk")
        if a.no_chrome or not chrome_drive.find_chrome():
            skip("the talking page in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
        else:
            with chrome_drive.Chrome(work=str(work), size=(1440, 900)) as c:
                group("the pages in a hidden browser", check_browser, c, w, "Bare talk", "My talk")
                group("The Assistant places them means photos and videos", check_places_videos, c, w, "Video talk", A)
    finally:
        w.stop()
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(base), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return ov.summary()


if __name__ == "__main__":
    sys.exit(main())
