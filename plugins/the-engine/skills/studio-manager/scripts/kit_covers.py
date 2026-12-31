"""The Assistant, by Horizon Found."""

import hashlib
import html
from pathlib import Path
from urllib.parse import quote

WORDS = {
    "photos": "Photo reel", "bts": "Behind the scenes", "broll": "B-roll reel", "talking": "Talking reel", "reel": "Reel",
    "carousel": "Carousel", "stories": "Stories",
    "first_reel": "Your first reel", "first_carousel": "Your first carousel", "first_stories": "Your first story",
    "new_reel": "+ New reel", "new_carousel": "+ New carousel", "new_stories": "+ New stories", "open": "Open",
    "open_carousel": "Open this carousel", "open_stories": "Open these stories",
    "slides_saved": "Slides saved", "slides_not": "Slides not saved yet. Save them before you post.",
    "stories_saved": "Saved", "stories_not": "Not saved yet. Save them before you post.", "more": "Show {n} more",
    "menu": "More", "archive": "Archive", "back": "Put it back", "see": "See archived ({n})", "saved": "Saved as a video", "open_talk": "Open this talking reel", "talk_started": "Started",
    "reels_t": "Reels", "reels_p": "Photos, behind the scenes, B-roll or talking to camera, cut to your song.",
    "carousel_p": "Lay out your slides, with photos that can stretch from one to the next.",
    "stories_p": "Sneak peeks and behind the scenes, made here instead of on your phone.",
}
e = html.escape


AWAY = "put-away.json"
KINDS = ("reel", "talk", "carousel", "stories")


def away(kit, sure=False):
    try:
        import ideas
        d = ideas._read(Path(kit) / ".kit" / AWAY, {})
    except Exception:
        if sure:
            raise
        d = {}
    d = d if isinstance(d, dict) else {}
    return {k: {i for i in (d.get(k) if isinstance(d.get(k), list) else []) if isinstance(i, str)} for k in KINDS}


def set_away(kit, kind, vid, on):
    if kind not in KINDS or not isinstance(vid, str) or not vid.replace("-", "").replace("_", "").isalnum() or len(vid) > 64:
        return False
    import arrange
    import ideas
    p = Path(kit) / ".kit" / AWAY
    with arrange.locked(p.with_suffix(".lock")):
        now = away(kit, sure=True)
        (now[kind].add if on else now[kind].discard)(vid)
        ideas._write(p, {k: sorted(v) for k, v in now.items()})
    if on:
        _step_off(kit, kind, vid, now)
    return True


def _step_off(kit, kind, vid, now):
    try:
        if kind == "reel":
            import reel_page as M
            vers, cur = M.listed_reels(kit)
            go = lambda to: M.version_from_page({"kit": Path(kit).name, "op": "switch", "id": to})
        elif kind == "talk":
            import talking_rec as TR
            i = TR.reel_info(kit)
            vers, cur = i["versions"], i["current"]
            go = lambda to: TR.version_op(kit, {"op": "switch", "id": to})
        else:
            return
        left = [v["id"] for v in vers if v["id"] not in now[kind]]
        if cur == vid and left:
            go(left[-1])
    except (Exception, SystemExit):
        pass


def _more(kind, vid, gone):
    return (f"<button class='cv-m' type='button' data-away='{kind}' data-id='{e(vid)}' data-on='{'0' if gone else '1'}' "
            f"title='{e(WORDS['menu'], quote=True)}' aria-label='{e(WORDS['menu'], quote=True)}'>&#8943;</button>")


def _archived(tiles, cls):
    if not tiles:
        return ""
    return (f"<button class='cv-see' type='button' aria-expanded='false'>{e(WORDS['see'].format(n=len(tiles)))}</button>"
            f"<div class='{cls} cv-gone' hidden>{''.join(tiles)}</div>")


def _put(attrs, words):
    return f"<button class='putit' type='button' {attrs} title='{e(words, quote=True)}' aria-label='{e(words, quote=True)}'></button>"


def _day(p, K):
    import kit as K_
    st, day = K_.cal_words(p)
    return (f"<span class='sw sw-{e(p.get('stage') or '')}'>{e(st + (' · ' + day if day else ''))}</span>"
            f"<span class='cv-o'>{e(K['c_strip'])}</span>")


def talks(kit):
    out = []
    try:
        import talking_rec as TR
        for v in TR.reel_info(kit)["versions"]:
            t = TR.load(kit, reel=v["id"])
            made = [m["project"] for m in (t.get("made") if isinstance(t.get("made"), list) else [])
                    if isinstance(m, dict) and isinstance(m.get("project"), str) and m["project"]]
            if isinstance(t.get("video"), str) and t["video"] or made:
                out.append({"id": v["id"], "name": v["name"], "project": made[-1] if made else ""})
    except (Exception, SystemExit):
        return out
    if out:
        try:
            import ideas
            st = ideas.calendar_state()
            for t in out:
                t["post"] = ideas.piece_on_calendar(kit, talk=t["id"], st=st)
        except (Exception, SystemExit):
            pass
    return out


def clips_of(kit):
    out = {}
    try:
        import reel_page as M
        import reels
        rec = M.load(kit)
        whole = M.made_videos(rec)
        made = {M.made_for(m) for m in rec.get("made") or [] if isinstance(m, dict)}
        for vid, d in reels.each(rec, M.REEL_LIVE, M.REEL_FIRST):
            d = d if isinstance(d, dict) else {}
            name = whole.get(vid)
            if name and "/" not in name and "\\" not in name and not name.startswith("."):
                out[vid] = (("video", name), True)
                continue
            saved = d.get("saved") if isinstance(d.get("saved"), dict) else {}
            if M.reel_kind(saved) not in ("bts", "broll"):
                continue
            ms = M.moments_of(d)
            ids = M.chosen_clips(saved, ms)
            lay = [x[2:] for x in saved.get("layout") or [] if isinstance(x, str) and x[:2] == "c:"]
            m = next((x for x in ms if ids and x["id"] == (lay[0] if lay and lay[0] in ids else ids[0])), None)
            if m is None:
                continue
            sel = saved.get("sel") if isinstance(saved.get("sel"), dict) else {}
            a, b = float(m.get("start") or 0), float(m.get("end") or 0)
            out[vid] = (("clip", str(m["video"]), a, max(a, b)), vid in made or bool(sel.get(M.style_of(saved))))
    except (Exception, SystemExit):
        pass
    return out


def reel_cover_source(kit, vid):
    got = clips_of(kit).get(vid)
    if got is None:
        return None
    if got[0][0] == "clip":
        return ("clip", kit) + got[0][1:]
    p = Path(kit) / "Reels" / got[0][1]
    return ("video", p) if p.is_file() and not p.is_symlink() else None


def clip_src(kit, vid, clips):
    got = clips.get(vid)
    return f"/talk-cover?kit={quote(Path(kit).name)}&reel={quote(vid)}&v={hashlib.sha1(repr(got[0]).encode('utf-8')).hexdigest()[:8]}" if got else ""


def fresh(f, cal, said, clips=None):
    return not (any(x[1] for x in (clips or {}).values()) or f["reels"] or f["reel_order"] or f["reel"] or f["slides"] or f["designs"]
                or f["stories"] or f["story_designs"] or said
                or cal["reels"] or cal["designs"] or cal["carousel"])


def _tile(attrs, title, pic, corner, kind, name, status):
    return (f"<div class='cv' tabindex='0' role='link' {attrs} title='{e(title, quote=True)}'><div class='cv-p'>{pic}<span class='cv-op' aria-hidden='true'>{e(WORDS['open'])}</span>{corner}</div>"
            f"<span class='cv-k'>{e(kind)}</span><b class='cv-n'>{e(name)}</b><div class='cv-s'>{status}</div></div>")


def reels_html(kit, f, cal, said, K, O, clips=None):
    kq, clips = quote(kit.name), clips or {}
    rows = [dict(r) for r in f["reels"]]
    if not rows and ((clips.get("v1") or (0, False))[1] or f["reel_order"] or f["reel"] or cal["reels"].get("v1")):
        rows = [{"id": "v1", "name": f.get("reel_name") or "Reel 1", "kind": f.get("reel_kind"), "project": f["reel"], "video": f["reel"] if f["reel_video"] else None,
                 "count": len(f["reel_order"]), "photos": f["reel_photos"]}]
    out, gone, hid = [], [], away(kit)
    for r in rows:
        p = cal["reels"].get(r["id"])
        ph = next((x for x in r["photos"] if not x["missing"]), None) or next((x for x in r["photos"] if x["have"]), None) or next(iter(r["photos"]), None)
        src = f"/kit-photo?kit={kq}&n={ph['n']}&size=s&v={quote(ph['v'] or '')}" if ph else ""
        clip = clips.get(r["id"]) if not src or r.get("kind") == "broll" or r.get("project") and r["project"] == r.get("video") else None
        if clip:
            src = clip_src(kit, r["id"], clips)
        pic = (f"<img src='{e(src)}' alt='' onerror=\"this.remove()\"><i class='cv-play' aria-hidden='true'>&#9654;</i>" if clip
               else f"<img class='wait' src='{e(src)}' data-again='{e(src)}' alt=''>" if src else f"<span class='cv-e'>{e(K['reel_empty'])}</span>")
        corner = "<i class='cv-ok' aria-hidden='true'>&#10003;</i>" if p is not None else _put(f"data-put='reel' data-reel='{e(r['id'])}'", K["c_put"])
        st = _day(p, K) if p is not None else ""
        if r.get("project"):
            st += (f"<span title='{e(O['saved_video'] + ' ' + r['project'], quote=True)}'>{e(WORDS['saved'])}</span>" if r["project"] == r.get("video")
                   else f"<span>{e(K['in_capcut'])} <b>{e(r['project'])}</b></span>")
        elif p is None:
            st += f"<span>{e(K['not_made'])}</span>"
        corner += _more("reel", r["id"], r["id"] in hid["reel"])
        (gone if r["id"] in hid["reel"] else out).append(_tile(f"data-reel='{e(r['id'])}'", O["open_this_reel"], pic, corner, WORDS.get(r.get("kind")) or WORDS["reel"], r["name"], st))
    for t in said:
        p = t.get("post")
        src = f"/talk-cover?kit={kq}&talk={quote(t['id'])}"
        pic = f"<img src='{e(src)}' alt='' onerror=\"this.remove()\"><i class='cv-play' aria-hidden='true'>&#9654;</i>"
        corner = "<i class='cv-ok' aria-hidden='true'>&#10003;</i>" if p is not None else _put(f"data-put='reel' data-talk='{e(t['id'])}'", K["c_put"])
        st = _day(p, K) if p is not None else ""
        if t["project"]:
            st += f"<span>{e(K['in_capcut'])} <b>{e(t['project'])}</b></span>"
        elif p is None:
            st += f"<span>{e(WORDS['talk_started'])}</span>"
        corner += _more("talk", t["id"], t["id"] in hid["talk"])
        (gone if t["id"] in hid["talk"] else out).append(_tile(f"data-talk='{e(t['id'])}'", WORDS["open_talk"], pic, corner, WORDS["talking"], t["name"], st))
    if not out:
        out.append(f"<div class='cv' tabindex='0' role='link' data-go='/reel.html?kit={kq}{'&amp;new=1' if gone else ''}'><div class='cv-p'><span class='cv-e'><em>+</em>{e(WORDS['first_reel'])}</span></div></div>")
    return "<div data-box='covers-reel'><div class='cvs'>" + "".join(out) + "</div>" + _archived(gone, "cvs") + "<p class='went'></p></div>"


def designs(kit, cal, kind, saved_strip="", saved_design=None, saved_files=()):
    import design
    k = design.STORIES if kind == "stories" else design.CAROUSEL
    out, saved = [], set()
    try:
        saved = design._designs_with_sets(kit, k)
        folder = design.designs_dir(kit, k)
        for d in design.list_designs(kit, k):
            p = cal["designs"].get(d["id"]) or (cal["carousel"] if kind == "carousel" and d["id"] == saved_design else None)
            if not design.preview_shown(d) or (design.untouched(kit, d, k, saved) and p is None):
                continue
            pv = folder / f"{d['id']}.preview.jpg"
            v = int(pv.stat().st_mtime * 1000) if pv.is_file() else 0
            src = (f"/design-preview?kit={quote(kit.name)}&design={quote(d['id'])}" + ("&kind=stories" if kind == "stories" else "") + f"&v={v}") if v and any(b.get("n") is not None or b.get("type") == "text" for b in d["state"]["blocks"]) else ""
            out.append({"id": d["id"], "name": d["name"], "src": src, "saved": d["id"] in saved, "post": p,
                        "strip": "" if src else _photos_strip(kit, d["state"]["blocks"])})
    except (Exception, SystemExit):
        out = []
    if saved_strip and not any(x["id"] == saved_design for x in out):
        out.insert(0, {"id": "", "away": _saved_id(saved_files), "files": saved_files, "of": saved_design if isinstance(saved_design, str) else "", "name": "", "src": "", "saved": True, "post": cal["carousel"] if kind == "carousel" else None, "strip": saved_strip})
    elif saved_strip:
        for x in out:
            if x["id"] == saved_design and not x["src"]:
                x["strip"] = saved_strip
    return out


def _photos_strip(kit, blocks):
    try:
        import arrange
        import kit as K_
        at = lambda b: float(b.get("x") or 0)
        nums = []
        for b in sorted((b for b in blocks if b.get("type") != "text" and type(b.get("n")) is int), key=at):
            if b["n"] not in nums:
                nums.append(b["n"])
        by = {x["n"]: x for x in arrange.sheet_rows(kit)}
        pics, _ = arrange.page_photos(kit, K_.load_rec(kit), [by[n] for n in nums[:5] if n in by])
        srcs = [f"/kit-photo?kit={quote(kit.name)}&n={x['n']}&size=s&v={quote(x['v'] or '')}" for x in pics if x["have"] or not x["missing"]]
        return K_._strip(srcs, 5, again=True) if srcs else ""
    except (Exception, SystemExit):
        return ""


def _saved_id(files):
    marks = []
    for p in files:
        try:
            st = Path(p).stat()
            marks.append((Path(p).name, st.st_size, int(st.st_mtime)))
        except OSError:
            marks.append((Path(p).name, 0, 0))
    return "saved-" + hashlib.sha1(repr(marks).encode("utf-8")).hexdigest()[:12]


def slides_door(kit, files, beside):
    try:
        import kit as K_
        rec = K_.load_rec(kit)
        if files and "(Canva)" in Path(files[0]).name:
            c = (rec.get("canva") if isinstance(rec.get("canva"), dict) else {}).get("carousel")
            url = c.get("edit_url") if isinstance(c, dict) else None
            return url if isinstance(url, str) and url.startswith("https://") else ""
        if beside and (rec.get("picks") or {}).get("carousel"):
            return f"/arrange.html?kit={quote(kit.name)}&piece=carousel"
    except (Exception, SystemExit):
        pass
    return ""


def designs_html(kit, kind, rows, K):
    kq, st = quote(kit.name), "&kind=stories" if kind == "stories" else ""
    door, hid = f"/design.html?kit={kq}{st}", away(kit)[kind]
    out, gone = [], []
    for x in rows:
        p, vid = x["post"], x["id"] or x["away"]
        attrs = f"data-put='{kind}'" + (f" data-design='{e(x['id'])}'" if x["id"] else "")
        corner = ("<i class='cv-ok' aria-hidden='true'>&#10003;</i>" if p is not None
                  else _put(attrs, K["c_put"]) if x["id"] or kind == "carousel" else "") + _more(kind, vid, vid in hid)
        pic = f"<img class='dprev' src='{e(x['src'])}' alt=''>" if x["src"] else x["strip"] or f"<span class='cv-e'>{e(K['reel_empty'])}</span>"
        name = "" if x["name"].strip().lower() == WORDS[kind].lower() else x["name"]
        said = WORDS[("slides" if kind == "carousel" else "stories") + ("_saved" if x["saved"] else "_not")]
        go = door + ("&design=" + quote(x["id"] or x.get("of") or "") if x["id"] or x.get("of") else "")
        if go == door and kind == "carousel":
            go = slides_door(kit, x.get("files") or (), any(y["id"] for y in rows)) or door
        into = gone if vid in hid else out
        into.append(f"<div class='cv cv-d{' cv-more' if into is out and len(out) >= SHOWN else ''}' tabindex='0' role='link' "
                    f"data-go='{e(go)}' "
                    f"title='{e(WORDS['open_' + kind], quote=True)}'><div class='cv-p'>{pic}<span class='cv-op' aria-hidden='true'>{e(WORDS['open'])}</span>{corner}</div>"
                    f"<span class='cv-k k-{kind}'>{e(WORDS[kind])}</span>" + (f"<b class='cv-n'>{e(name)}</b>" if name else "")
                    + f"<div class='cv-s'>{_day(p, K) if p is not None else ''}<span>{e(said)}</span></div></div>")
    more = len(out) - SHOWN
    if not out:
        shape = " cv-st" if kind == "stories" else " cv-45"
        first = door + ("&new=1" if rows else "")
        inside = (f"<div class='cv{shape}' tabindex='0' role='link' data-go='{e(first)}'><div class='cv-p'><span class='cv-e'><em>+</em>"
                  f"{e(WORDS['first_' + kind])}</span></div></div>")
    else:
        inside = "<div class='cvd'>" + "".join(out) + "</div>" + (f"<button class='cv-all' type='button'>{e(WORDS['more'].format(n=more))}</button>" if more > 0 else "")
    return f"<div data-box='covers-{kind}'>{inside}{_archived(gone, 'cvd')}<p class='went'></p></div>"


def box_html(piece, title, ratio, sub, inside, status, new_href):
    return (f"<section class='piece' data-piece='{piece}'><div><div class='top'><h2>{e(title)}<span class='ratio'>{ratio}</span></h2>"
            f"<a class='cta' href='{e(new_href)}'>{e(WORDS['new_' + piece])}</a></div><p class='sub'>{e(sub)}</p>{inside}{status}</div></section>")


SHOWN = 4
REEL, SLIDE = 9 / 16, 4 / 5


def _framed(url, facts, shape):
    fs, w, h = (facts or {}).get("faces") or [], (facts or {}).get("w") or 0, (facts or {}).get("h") or 0
    if not fs or not w or not h:
        return url, "50% 30%"
    x, y, fw, fh = max(fs, key=lambda q: q[2] * q[3])

    def at(mid, seen):
        left = min(max(mid - seen / 2, 0), 1 - seen)
        return round(100 * left / (1 - seen)) if seen < .999 else 50
    ratio = w / h
    return (url, f"{at(x + fw / 2, shape / ratio)}% 50%") if ratio > shape else (url, f"50% {at(y + fh / 2, ratio / shape)}%")


def first_photos(kit, rec):
    import arrange
    want, look = 7, 14
    try:
        rows = arrange.sheet_rows(kit)
        tall = [r for r in rows if r.get("way") == "tall"]
        pool = tall if len(tall) >= want else rows
        if not pool:
            return {}
        k = len(pool)
        idx = sorted({round((i + .5) * k / look - .5) for i in range(look)}) if k > look else list(range(k))
        got, _ = arrange.page_photos(kit, rec, [pool[i] for i in idx])
        have = [x for x in got if x["have"] or not x["missing"]]
        if not have:
            return {}
        kq = quote(kit.name)
        url = {x["n"]: f"/kit-photo?kit={kq}&n={x['n']}&size=s&v={quote(x['v'] or '')}" for x in have}
        seen = {}
        try:
            import faces
            seen = faces.for_kit(kit, [x["n"] for x in have]) or {}
        except (Exception, SystemExit):
            seen = {}
        near = lambda n: max([q[2] * q[3] for q in (seen.get(n) or {}).get("faces") or []] or [0])
        nums = [x["n"] for x in have]
        if any(near(n) for n in nums):
            best = sorted(nums, key=near, reverse=True)
            close = best[:4]
            rest = [n for n in nums if n not in close] or nums
        else:
            step = [nums[round(i * (len(nums) - 1) / (want - 1))] for i in range(want)] if len(nums) > 1 else nums * want
            close, rest = [step[3], step[1], step[4], step[6]], [step[0], step[2], step[5]]
        close = [close[i % len(close)] for i in range(4)]
        rest = [rest[round(i * (len(rest) - 1) / 2)] for i in range(3)]
        fr = lambda ns, shape: [_framed(url[n], seen.get(n), shape) for n in ns]
        return {"reel": fr(close[:1], REEL), "carousel": fr(rest, SLIDE), "stories": fr(close[1:], REEL)}
    except (Exception, SystemExit):
        return {}


def first_html(kit, pics, doors, ctas):
    img = lambda p: f"<img class='wait' src='{e(p[0])}' data-again='{e(p[0])}' alt='' style='object-position:{p[1]}'>"
    three = (("reel", "r", WORDS["reels_t"], WORDS["reels_p"]), ("carousel", "c", WORDS["carousel"], WORDS["carousel_p"]),
             ("stories", "s", WORDS["stories"], WORDS["stories_p"]))
    return "".join(
        f"<a class='piece' data-piece='{piece}' href='{e(doors[piece])}'><span class='art {k}' aria-hidden='true'>{''.join(img(p) for p in pics[piece])}"
        + ("<i class='cv-play'>&#9654;</i>" if k == "r" else "") +
        f"</span><span class='ftx'><h2>{e(t)}</h2><span class='sub'>{e(p)}</span><span class='cta'>{e(ctas[piece])} &rarr;</span></span></a>"
        for piece, k, t, p in three)


CSS = """
#pieces.covers .piece{grid-template-columns:minmax(0,1fr)}#pieces.covers .piece .sub{max-width:62em}#pieces.covers .went{margin:0;min-height:0}#pieces.covers .went:not(:empty){margin:.6rem 0 0}
#pieces.covers .status{flex-wrap:nowrap;font-size:12.5px;margin-top:.6rem;color:var(--ink-2)}#pieces.covers .status .dot{display:none}
.cvs{display:grid;grid-template-columns:repeat(auto-fill,minmax(118px,1fr));gap:18px 14px;align-items:start}.cv{min-width:0;cursor:pointer}
.cv-p{position:relative;width:110px;height:196px;background:#ECE8E0}.cv-p img{width:100%;height:100%;object-fit:cover;object-position:center 30%;display:block}
.cv-e{display:grid;place-content:center;text-align:center;box-sizing:border-box;width:100%;height:100%;border:1.5px dashed #D5CDBF;background:#FDFBF7;color:var(--ink-2);font-size:11.5px;line-height:1.35;padding:8px}.cv-e em{display:block;font-style:normal;font-size:24px;font-weight:300;line-height:1;color:#D9603A;margin-bottom:6px}
.cv-k{display:block;font-size:10.5px;font-weight:600;line-height:1.3;letter-spacing:.08em;text-transform:uppercase;color:#D9603A;margin:9px 0 2px}.cv-k.k-carousel{color:#3F6E8C}.cv-n{display:block;font-size:13px;line-height:1.3;font-weight:700;overflow-wrap:anywhere}
.cv-s{font-size:11.5px;line-height:1.4;color:var(--ink-2);margin-top:3px;overflow-wrap:anywhere}.cv-s>span{display:block}.cv .sw,.cv-l .sw{border:0;padding:0;margin:0;background:none;font-size:11.5px;font-weight:600;color:#2F7D4F}
.cv-l{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 10px;font-size:12px;color:var(--ink-2)}.cv-l .cv-k{flex-basis:100%;margin-bottom:0}.cv-w{position:relative;width:fit-content;max-width:100%}
#pieces.covers .putit{position:absolute;top:6px;right:6px;z-index:3;width:28px;height:28px;margin:0;padding:0;border:0;border-radius:50%;cursor:pointer;box-shadow:0 1px 5px rgba(31,36,48,.25);background:rgba(255,255,255,.96) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%231F2430' stroke-width='2' stroke-linecap='round'%3E%3Cpath d='M20 11V6a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v13a1 1 0 0 0 1 1h7M4 10h16M8 3v4M16 3v4M18 15v6M15 18h6'/%3E%3C/svg%3E") center/16px no-repeat}
#pieces.covers .putit:hover{background-color:#FBD9CB}#pieces.covers .putit:focus-visible{outline:2px solid #D9603A;outline-offset:2px}
.cv-ok{position:absolute;top:6px;right:6px;width:26px;height:26px;border-radius:50%;background:#2F7D4F;color:#fff;font:700 13px/26px Helvetica,Arial,sans-serif;text-align:center}
.cv-play{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:34px;height:34px;border-radius:50%;background:rgba(255,255,255,.94);color:#1F2430;font:400 12px/34px Helvetica,Arial,sans-serif;text-align:center;text-indent:2px;pointer-events:none}
.cvd{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px 18px;align-items:start}.cv.cv-d .cv-p{width:fit-content;max-width:100%;height:auto;background:none}.cv.cv-45 .cv-p{width:112px;height:140px}.cv.cv-st .cv-p{width:90px;height:160px}
[data-piece=carousel]{--dh:96px}[data-piece=stories]{--dh:120px}#pieces.covers .cv-d .cv-p img.dprev{display:block;width:auto;height:var(--dh);max-width:100%;max-height:none;object-fit:cover;object-position:left}
#pieces.covers .cv-d .strip{max-width:100%;overflow:hidden}#pieces.covers .cv-d .strip img:not(.dprev){flex:none!important;width:auto!important;height:var(--dh)!important}.cv-d .cv-s .sw,.cv-d .cv-s .cv-o{display:inline;margin-right:6px}.cv.cv-d .cv-p>.cv-e{width:240px;max-width:100%;height:var(--dh)}.cv-more{display:none}.cvd.all .cv-more{display:block}
.cv-m{position:absolute;top:6px;left:6px;z-index:3;width:28px;height:28px;padding:0;border:0;border-radius:50%;background:rgba(255,255,255,.96);color:#1F2430;font:700 15px/28px Helvetica,Arial,sans-serif;cursor:pointer;box-shadow:0 1px 5px rgba(31,36,48,.25);opacity:0;transition:opacity .16s}.cv:hover .cv-m,.cv:focus-within .cv-m,.cv-m[aria-expanded=true]{opacity:1}.cv-m:hover{background:#FBD9CB}@media(hover:none){.cv-m{opacity:1}}
.cv-pop{position:absolute;top:38px;left:6px;z-index:9;background:#fff;border-radius:10px;padding:5px;box-shadow:0 0 0 1px #E9E4DA,0 12px 28px rgba(31,36,48,.2)}.cv-pop button{display:block;border:0;background:none;padding:9px 14px;font:600 13px/1 var(--sans);color:var(--ink);cursor:pointer;border-radius:7px;white-space:nowrap}.cv-pop button:hover,.cv-pop button:focus-visible{background:#FBE9E0;outline:0}
.cv-see{display:block;margin-top:16px;border:0;background:none;padding:0;font:500 13px/1.3 var(--sans);color:var(--ink-2);text-decoration:underline;text-underline-offset:3px;cursor:pointer}.cv-see:hover{color:var(--ink)}.cv-gone{margin-top:14px}.cv-gone[hidden]{display:none}.cv-gone .cv-p{opacity:.6}.cv-gone .cv:hover .cv-p{opacity:1}
.cv-k.k-stories{color:#C26A8D}.cv-all{margin-top:14px;border:1.5px solid rgba(31,36,48,.22);background:#fff;color:var(--ink);border-radius:999px;padding:.55rem 1rem;font:600 13px/1 var(--sans);cursor:pointer}.cv-all:hover{background:var(--ink);color:#fff}
#pieces.covers .piece{cursor:default}#pieces.covers .piece:hover{transform:none;box-shadow:0 0 0 2px #F6CDBB,0 10px 30px rgba(31,36,48,.07)}#pieces.covers .cta{text-decoration:none;color:#fff;transition:background .15s,transform .15s}#pieces.covers .cta:hover,#pieces.covers .cta:focus-visible{background:#D9603A;transform:translateY(-1px)}
.cv{outline:0}.cv-p{transition:box-shadow .16s,transform .16s}.cv:hover .cv-p,.cv:focus-visible .cv-p{box-shadow:0 0 0 2px #D9603A,0 10px 22px rgba(31,36,48,.2);transform:translateY(-4px)}
.cv-op{position:absolute;left:50%;bottom:10px;transform:translateX(-50%);z-index:2;background:rgba(31,36,48,.88);color:#fff;font:600 11.5px/1 var(--sans);padding:6px 12px;border-radius:999px;opacity:0;transition:opacity .16s;pointer-events:none}.cv:hover .cv-op,.cv:focus-visible .cv-op{opacity:1}.cv:has(.putit:hover,.cv-m:hover,.cv-pop) .cv-op{opacity:0}
@media(prefers-reduced-motion:reduce){.cv-p,#pieces.covers .cta{transition:none;transform:none!important}}@media(max-width:700px){.cvd{grid-template-columns:minmax(0,1fr)}}
#pieces.covers .strip{gap:4px}#pieces.covers .strip .more{display:none}#pieces.covers .cvs+.went+*,#pieces.covers .piece .status:has(#capcut){margin-top:1.1rem}#pieces.covers .strip img{border-radius:0;box-shadow:none}
#pieces.first{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin-top:1.2rem}#pieces.first .piece{display:flex;flex-direction:column;align-items:stretch;gap:0;margin:0;padding:0;overflow:hidden}
#pieces.first .art{position:relative;display:flex;align-items:center;justify-content:center;height:270px;background:#F6F2EA;overflow:hidden}#pieces.first .art img{display:block;flex:none;object-fit:cover;box-shadow:0 4px 14px rgba(31,36,48,.18)}
#pieces.first .art.r img{height:226px;width:127px}#pieces.first .art .cv-play{width:44px;height:44px;font-size:15px;line-height:44px;text-indent:3px}#pieces.first .art.c img{height:150px;width:120px;border-right:2px solid #F6F2EA}
#pieces.first .art.s img{height:200px;width:112px;border:3px solid #fff;margin:0 -16px}#pieces.first .art.s img:nth-child(1){transform:rotate(-6deg)}#pieces.first .art.s img:nth-child(2){position:relative;z-index:1;transform:translateY(-6px)}#pieces.first .art.s img:nth-child(3){transform:rotate(6deg)}
#pieces.first .ftx{display:flex;flex-direction:column;align-items:flex-start;gap:8px;flex:1;padding:18px 20px 22px}#pieces.first .ftx h2{font-size:22px}#pieces.first .ftx .sub{margin:0 0 8px;line-height:1.45}#pieces.first .ftx .cta{margin-top:auto}
@media(max-width:760px){#pieces.first{grid-template-columns:minmax(0,1fr)}}
"""

OPEN_SCRIPT = r"""
(function(){
  const kit = document.body.dataset.kit;
  function open(c){
    if (/^https:/.test(c.dataset.go || '')) { window.open(c.dataset.go, '_blank', 'noopener'); return; }
    if (c.dataset.go) { location.href = c.dataset.go; return; }
    if (c.dataset.reel) { location.href = '/reel.html?kit=' + encodeURIComponent(kit) + '&reel=' + encodeURIComponent(c.dataset.reel); return; }
    const go = function(){ location.href = '/talking.html?kit=' + encodeURIComponent(kit); };
    fetch('/talking-version', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({kit: kit, op: 'switch', id: c.dataset.talk})}).then(go, go);
  }
  function archive(m, b){
    const box = m.closest('[data-box]'), say = function(t){ const w = document.querySelector('[data-box="' + box.dataset.box + '"] .went'); if (w) w.textContent = t || ''; };
    b.disabled = true;
    fetch('/single-archive', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({kit: kit, what: m.dataset.away, id: m.dataset.id, on: m.dataset.on === '1'})})
      .then(function(r){ return r.json(); }).then(function(j){
        if (!j || !j.ok) throw new Error('no');
        return fetch(location.href, {cache: 'no-store'}).then(function(r){ return r.text(); });
      }).then(function(t){
        const n = new DOMParser().parseFromString(t, 'text/html').querySelector('[data-box="' + box.dataset.box + '"]');
        if (!n) { location.reload(); return; }
        const now = document.importNode(n, true);
        now.querySelectorAll('img.wait').forEach(function(i){ i.classList.remove('wait'); });
        box.replaceWith(now);
      }).catch(function(){ b.disabled = false; say(__DIDNT__); });
  }
  document.addEventListener('click', function(ev){
    if (ev.defaultPrevented || !ev.target.closest) return;
    const m = ev.target.closest('.cv-m');
    const was = document.querySelector('.cv-pop'), from = was && was.previousElementSibling;
    const put = ev.target.closest('.cv-pop button');
    if (put) { ev.preventDefault(); ev.stopPropagation(); archive(from, put); return; }
    if (was) { was.remove(); from.setAttribute('aria-expanded', 'false'); }
    if (m) {
      ev.preventDefault(); ev.stopPropagation();
      if (from === m) return;
      const p = document.createElement('div'), b = document.createElement('button');
      p.className = 'cv-pop'; b.type = 'button'; b.textContent = m.dataset.on === '1' ? __ARCHIVE__ : __BACK__;
      p.appendChild(b); m.after(p); m.setAttribute('aria-expanded', 'true'); b.focus();
      return;
    }
    if (was) { ev.preventDefault(); ev.stopPropagation(); return; }
    const see = ev.target.closest('.cv-see');
    if (see) { const g = see.nextElementSibling; g.hidden = !g.hidden; see.setAttribute('aria-expanded', String(!g.hidden)); return; }
    const all = ev.target.closest('.cv-all');
    if (all) { all.previousElementSibling.classList.add('all'); all.remove(); return; }
    const c = ev.target.closest('.cv');
    if (c) { ev.preventDefault(); ev.stopPropagation(); open(c); }
  }, true);
  document.addEventListener('keydown', function(ev){
    const pop = document.querySelector('.cv-pop');
    if (ev.key === 'Escape' && pop) { const m = pop.previousElementSibling; pop.remove(); m.setAttribute('aria-expanded', 'false'); m.focus(); return; }
    if (ev.key === 'Enter' && ev.target.classList && ev.target.classList.contains('cv')) { ev.preventDefault(); open(ev.target); }
  });
})();
""".replace("__ARCHIVE__", repr(WORDS["archive"])).replace("__BACK__", repr(WORDS["back"])).replace("__DIDNT__", repr("That didn't save. Try it again."))
