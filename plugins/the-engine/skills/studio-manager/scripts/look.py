#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import html
import re
from pathlib import Path
from urllib.parse import parse_qs, quote

HERE = Path(__file__).resolve().parent
FONT_DIR = HERE.parent.parent.parent / "shared" / "fonts"

FAMILY = "Assistant Sans"
FACES = (("DMSans-Regular", 400), ("DMSans-Medium", 500), ("DMSans-SemiBold", 600))
FACE_FILES = tuple(f for f, _ in FACES)
FONT_ROUTE = "/look-font"

SANS = "'Assistant Sans',-apple-system,BlinkMacSystemFont,'Helvetica Neue','Segoe UI',Arial,sans-serif"

COLORS = (
    ("cream", "#FAFAF6"),
    ("paper", "#FFFFFF"),
    ("ink", "#1F2430"),
    ("ink-2", "#646B78"),
    ("coral", "#F07F5A"),
    ("coral-2", "#D4643F"),
    ("coral-l", "#FCE6DD"),
    ("sand-l", "#ECEAF6"),
    ("line", "rgba(31,36,48,.12)"),
    ("long", "#2f7d57"), ("long-l", "#dcefe5"),
    ("quick", "#7a5bb0"), ("quick-l", "#ebe3f7"),
    ("ink-deep", "#2F6F6B"), ("ocean", "#5EB5A9"), ("ocean-l", "#DCEFEA"),
    ("sun", "#F2CF72"), ("sun-l", "#FBF2D6"), ("lime", "#CDE9D6"),
)
COLOR = dict(COLORS)

ROOT = (":root{" + "".join("--%s:%s;" % kv for kv in COLORS)
        + "--sans:" + SANS + ";--ease:cubic-bezier(.2,.7,.2,1);--r:22px;"
        + "--shadow:0 30px 60px -30px rgba(31,36,48,.35)}")

BASE = r"""
*{box-sizing:border-box}
body{margin:0;background:var(--cream);color:var(--ink);font:400 16px/1.55 var(--sans);-webkit-font-smoothing:antialiased}
.eyebrow{font:600 11px/1.3 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--coral-2)}
.homelink{display:inline-flex;align-items:center;gap:.45em;font:600 13.5px/1 var(--sans);color:#fff;background:var(--ink);text-decoration:none;padding:10px 16px 10px 13px;border-radius:999px;white-space:nowrap;transition:background .2s}.homelink:hover{background:var(--coral-2)}
h1 em,.swap,.accent{font:inherit;font-style:normal;color:var(--coral-2);letter-spacing:inherit;text-decoration:none}
"""

CRUMBS = r"""
.crumbs{display:flex;flex-wrap:wrap;align-items:center;gap:.45rem;font:600 13.5px/1.3 var(--sans);min-width:0}
.crumbs a{color:inherit;text-decoration:none;padding:.42rem .75rem;border-radius:999px;background:rgba(128,128,128,.12)}
.crumbs a:hover{background:var(--coral-2);color:#fff}
.crumbs .sep{opacity:.45}
.crumbs .here{padding:.42rem .2rem;opacity:.75}
.crumbs a,.crumbs .here{overflow-wrap:anywhere}
"""
SEARCH_MAG = ("input[type=search]:not([data-nomag]){background-image:url(\"data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAABVElEQVR42u2ZwRGEIAxFLcESKIESKIX7XrYEOrAES7AESqAES7AEF2dwZochrEJQ4nL4JxXzIAkhdK+36iirawANoAGgD8qshBOjAMCtBitjtQIy7h1eE4C0miNGQ5rdt7cBbLOoEwz3pTFWJGXWFwTjdy25q3HW+Jgxk5X6CuBdyj2LfStLA8SMHw5mG+beRYU46vMLkFl4YgwZwJ14CQANGN9n+G4PQGhsAFnA+F8QEhMglOcxNyMO7BMoABwIWOxyYMiZpLMDs0K1U/JExR6aQJ4vVZRNgTjLBvBnRRUEUIH/ZQGEllUUBBCp7npmwKsBxF8DkHch8kH8iDRKfiMjX0qQL+YeUU6TP9BceaRcSx0przrUbxqptlWSIe5ubGVD1NBaHHMgamnuJkPU1F5PgqjtguM0RI3XRhAEo3RHNlIH8CFIuZAfT6xdszaABvBggA8Q6eaxzQRZQAAAAABJRU5ErkJggg==\")!important;"
              "background-repeat:no-repeat!important;background-position:12px center!important;background-size:16px 16px!important;"
              "padding-left:36px!important}")
BASE = BASE + CRUMBS + SEARCH_MAG
CRUMBS_SAVED = "body:not(.live) .crumbs a{pointer-events:none;background:none;padding:.42rem .2rem;opacity:.75}"

CRUMB_WORDS = {
    "home": "Home",
    "where": "Where you are",
    "post_kit": "{shoot} post kit",
    "post_kit_none": "Post kit",
    "sep": "›",
}
HOME_PATH = "/home"
DATE_FIRST = re.compile(r"^\d{4}-\d{2}-\d{2}\s+")


def short_name(name):
    return DATE_FIRST.sub("", name) or name


def _path_only(href):
    if not isinstance(href, str) or not href.startswith("/") or href.startswith("//") or "://" in href or any(c in href for c in "\r\n\t"):
        raise ValueError("a crumb's link must be a path of this server, like /home, not %r" % (href,))
    return href


def crumbs(trail):
    steps = [(CRUMB_WORDS["home"], HOME_PATH)]
    for step in trail:
        if not isinstance(step, (tuple, list)) or len(step) != 2 or not isinstance(step[0], str) or not step[0].strip():
            raise ValueError("each step of the path is (label, href), the label a few words: %r" % (step,))
        steps.append((step[0], step[1]))
    out = []
    for i, (label, href) in enumerate(steps):
        last = i == len(steps) - 1
        if i:
            out.append("<span class='sep' aria-hidden='true'>%s</span>" % CRUMB_WORDS["sep"])
        if href is not None and not last:
            out.append("<a href='%s'>%s</a>" % (html.escape(_path_only(href), quote=True), html.escape(label)))
        elif last:
            out.append("<span class='here' aria-current='page'>%s</span>" % html.escape(label))
        else:
            out.append("<span class='here'>%s</span>" % html.escape(label))
    return "<nav class='crumbs' aria-label='%s'>%s</nav>" % (CRUMB_WORDS["where"], "".join(out))


def kit_page_path(kit_name):
    return "/content/" + quote(kit_name, safe="") + "/Post%20kit.html"


def kit_trail(kit_name):
    try:
        import single_posts
        if isinstance(kit_name, str) and single_posts.is_standing_name(kit_name):
            return [(single_posts.WORDS["h1_plain"], "/single-posts")]
    except Exception:
        pass
    return [(CRUMB_WORDS["post_kit"].format(shoot=kit_shown(kit_name)), kit_page_path(kit_name))]


def kit_shown(kit_name):
    try:
        if isinstance(kit_name, str) and kit_name not in ("", ".", "..") and not re.search(r"[/\\\x00]", kit_name):
            import json
            import posts
            h = posts.home()
            if h:
                rec = json.loads((Path(h) / posts.CONTENT_NAME / kit_name / ".kit" / "kit.json").read_text(encoding="utf-8"))
                if isinstance(rec, dict):
                    return posts.shown_name(rec, short_name(kit_name))
    except Exception:
        pass
    return short_name(kit_name)


def font_css(route=FONT_ROUTE):
    return "".join(
        "@font-face{font-family:'%s';src:url('%s?f=%s') format('truetype');font-weight:%d;font-style:normal;"
        "font-display:swap}" % (FAMILY, route, key, wt) for key, wt in FACES)


def head_css(route=FONT_ROUTE):
    return font_css(route) + ROOT + BASE


def serve_font(handler, query):
    try:
        q = parse_qs(query or "", keep_blank_values=True)
    except ValueError:
        return handler.send_error(404)
    vals = q.get("f") or []
    if len(vals) != 1 or len(q) != 1 or vals[0] not in FACE_FILES:
        return handler.send_error(404)
    try:
        data = (FONT_DIR / (vals[0] + ".ttf")).read_bytes()
    except OSError:
        return handler.send_error(404)
    handler.send_response(200)
    handler.send_header("Content-Type", "font/ttf")
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Cache-Control", "private, max-age=604800")
    handler.end_headers()
    try:
        handler.wfile.write(data)
    except (BrokenPipeError, ConnectionResetError, OSError):
        pass
