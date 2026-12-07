"""Round 15 (Nicole's approved mock-up, Dec 4, "One top bar", flow fixes Dec 3/nav-*.html): one top bar on every page
but home, and a shoot row inside a shoot.

The bar: THE ASSISTANT by Horizon Found · Home · Post kits · Single posts · Calendar · Grid · Library · today's date,
the page you are on underlined in coral. Inside a shoot (its big ideas page, its reel pages, its carousel and stories
designer; NOT its post kit page) a second row: the shoot's cover and name, then Post kit · Ideas · Reels · Carousel ·
Stories.

It is put in by the page server (posting_queue._PageWriter, the one place every page passes through, as the ideas note
is): page(path, query, body) returns the body with the bar as the first thing in its .wrap and its look in the <head>.
Each page's old top row (its crumbs, "← Home", "Back to home", the brand and date) sits right after the bar and is
hidden by the bar's own rules, never taken out, so no page's script loses anything it looks for. A page with no .wrap,
and home, are left exactly as they were."""

import html
import re
from datetime import date
from urllib.parse import parse_qs, quote

MAIN = (("Home", "/home"), ("Post kits", "/make-posts"), ("Single posts", "/single-posts"), ("Calendar", "/calendar"),
        ("Grid", "/calendar?view=grid"), ("Library", "/library"))
SHOOT = ("Post kit", "Ideas", "Reels", "Carousel", "Stories")
WORDS = {"main": "Main", "shoot": "This shoot"}       # the two rows' aria-labels
NO_BAR = ("/", "/home")

# Her mock-up's .nv rules, exactly ("One top bar (how it was made).py"); the last lines are ours: the old rows
# the bar replaces, hidden.
CSS = """
.nv{font:12px/1.5 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.04em;color:#16161A;margin:0 0 22px}
.nv-top{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:20px;border-bottom:1.5px solid #16161A;padding:var(--nvpad,0) 0 10px}
.nv-brand{white-space:nowrap}.nv-brand b{color:#D9603A}
.nv-links{display:flex;justify-content:center;gap:24px}
.nv a{color:#16161A;text-decoration:none;white-space:nowrap}
.nv-links a,.nv-shoot a{padding:2px 0 3px;border-bottom:1.5px solid transparent}
.nv-links a:hover,.nv-shoot a:hover{border-bottom-color:#C9C4BB}.nv a.on{border-bottom-color:#D9603A}
.nv-date{text-align:right;white-space:nowrap}
.nv-shoot{display:flex;justify-content:center;align-items:center;gap:24px;padding:10px 0;border-bottom:1px solid #DCD6CC}
.nv-sn{display:flex;align-items:center;gap:7px;color:#D9603A;font-weight:700;white-space:nowrap}
.nv-sn img{width:18px;height:22px;object-fit:cover}
@media (max-width:700px){.nv-top{grid-template-columns:1fr auto;row-gap:8px}.nv-links{grid-column:1/-1;grid-row:2;justify-content:flex-start;overflow-x:auto;scrollbar-width:none;gap:20px}
.nv-links::-webkit-scrollbar,.nv-shoot::-webkit-scrollbar{display:none}.nv-shoot{justify-content:flex-start;overflow-x:auto;scrollbar-width:none;gap:20px}}
@media (max-width:700px){.nv-top{flex-wrap:wrap;gap:8px 16px}.nv-links{order:3;flex-basis:100%;gap:16px}.nv-date{margin-left:auto}}
/* ours (v39 fix): a window (or the app's pane) a little wider than that still has no room for one row: the links go under it */
@media (min-width:701px) and (max-width:860px){.nv-top{grid-template-columns:1fr auto;row-gap:8px}.nv-links{grid-column:1/-1;grid-row:2;justify-content:flex-start}}
/* ours (v39 fix): on a narrow phone a long date wraps, so no page slides sideways */
@media (max-width:480px){.nv-top{grid-template-columns:auto minmax(0,1fr)}.nv-date{white-space:normal}}
.nv+.bar,.nv+.top,.nv+.top+.crumb,.nv+.bar+nav.crumbs{display:none!important}
"""

# The calendar's own Calendar | Grid switch changes the view with no new page: Calendar or Grid in the bar follows it.
CAL_JS = ("(function(){var b=document.body,a=document.querySelectorAll('.nv-links a[data-v]');function f(){var g=b.classList.contains('gridv');"
          "a.forEach(function(x){x.classList.toggle('on',(x.dataset.v==='grid')===g);});}"
          "new MutationObserver(f).observe(b,{attributes:true,attributeFilter:['class']});f();})();")

WRAP = re.compile(r"""<div\s+class=(["'])wrap\1\s*>""")


def today_words(d=None):
    d = d or date.today()
    return f"{d:%A}, {d:%B} {d.day}"


def _one(q, k):
    v = q.get(k) or [""]
    return v[0]


def _kit_kind(name):
    """'single' for the standing Single posts kit, 'vault' for the library's own kit, else 'shoot'. Never stops a page."""
    try:
        import single_posts
        if single_posts.is_standing_name(name):
            return "single"
    except Exception:  # noqa: BLE001
        pass
    try:
        import arrange
        import vault
        k = arrange.kit_by_name(name)
        if k is not None and vault.is_vault(k):
            return "vault"
    except Exception:  # noqa: BLE001
        pass
    return "shoot"


def where(path, query):
    """(main link underlined, kit folder name or None, shoot-row link underlined or None) for a page, or None: no bar."""
    if path in NO_BAR:
        return None
    q = parse_qs(query or "", keep_blank_values=True)
    if path == "/calendar":
        return ("Grid" if _one(q, "view") == "grid" else "Calendar", None, None)
    if path == "/make-posts":
        return ("Post kits", None, None)
    if path in ("/single-posts", "/single-ideas"):
        return ("Single posts", None, None)
    if path in ("/library", "/vault"):
        return ("Library", None, None)
    kit, row = None, None
    m = re.match(r"^/content/([^/]+)/Post kit\.html$", path)
    if m:
        kit = m.group(1)
    elif path == "/shoot-ideas":
        kit, row = _one(q, "kit"), "Ideas"
    elif path in ("/reel.html", "/talking.html") or (path == "/arrange.html" and _one(q, "piece") == "reel"):
        kit, row = _one(q, "kit"), "Reels"
    elif path == "/design.html":
        kit, row = _one(q, "kit"), ("Stories" if _one(q, "kind") == "stories" else "Carousel")
    elif path in ("/words.html", "/arrange.html"):
        kit = _one(q, "kit")
    if not kit:
        return (None, None, None)
    kind = _kit_kind(kit)
    if kind == "single":
        return ("Single posts", None, None)
    if kind == "vault":
        return ("Library", None, None)
    return ("Post kits", kit, row)


def _link(label, href, on, extra=""):
    return f"<a href='{html.escape(href, quote=True)}'{' class=on' if on else ''}{extra}>{html.escape(label)}</a>"


def shoot_row(kit, on):
    import look
    q = quote(kit, safe="")
    go = {"Post kit": look.kit_page_path(kit), "Ideas": f"/shoot-ideas?kit={q}", "Reels": f"/reel.html?kit={q}",
          "Carousel": f"/design.html?kit={q}", "Stories": f"/design.html?kit={q}&kind=stories"}
    try:
        import kit as kitmod
        go["Reels"] = kitmod.reel_door(kit)
    except Exception:  # noqa: BLE001
        pass
    name = look.kit_shown(kit)
    try:                                     # the post kit page's own name for it (kit.shown_name), "Naya"
        import arrange
        import kit as kitmod
        k = arrange.kit_by_name(kit)
        if k is not None:
            name = kitmod.shown_name(k) or name
    except Exception:  # noqa: BLE001
        pass
    return (f"<nav class='nv-shoot' aria-label='{WORDS['shoot']}'><span class='nv-sn'><img src='/kit-cover?kit={html.escape(q, quote=True)}&amp;i=1' alt=''>"
            f"{html.escape(name.upper())}</span>" + "".join(_link(x, go[x], x == on) for x in SHOOT) + "</nav>")


def bar(on, kit=None, row=None, pad="0", calendar=False):
    links = "".join(_link(label, href, label == on, f" data-v='{'grid' if label == 'Grid' else 'cal'}'" if calendar and label in ("Calendar", "Grid") else "")
                    for label, href in MAIN)
    h = (f"<div class='nv' style='--nvpad:{pad}'><div class='nv-top'><span class='nv-brand'><b>THE ASSISTANT</b> by Horizon Found</span>"
         f"<nav class='nv-links' aria-label='{WORDS['main']}'>{links}</nav><span class='nv-date'>{html.escape(today_words())}</span></div>")
    if kit and row:
        h += shoot_row(kit, row)
    if calendar:
        h += f"<script>{CAL_JS}</script>"         # inside the bar, so the old row stays right after it (the hiding rules)
    return h + "</div>"


def page(path, query, body):
    """The page's body (bytes) with the bar put in, or the same bytes when the page gets none."""
    try:
        w = where(path, query)
        if w is None:
            return body
        text = body.decode("utf-8")
        m = WRAP.search(text)
        if not m or "class='nv'" in text:
            return body
        after = text[m.end():m.end() + 40].lstrip()
        pad = "22px" if re.match(r"""<div\s+class=(["'])bar\1""", after) else "0"
        on, kit, row = w
        text = text[:m.end()] + bar(on, kit, row, pad, calendar=path == "/calendar") + text[m.end():]
        i = text.find("</head>")
        style = f"<style id='nvCss'>{CSS}</style>"
        text = text[:i] + style + text[i:] if i >= 0 else style + text
        return text.encode("utf-8")
    except Exception:  # noqa: BLE001  (the page goes out as it was)
        return body
