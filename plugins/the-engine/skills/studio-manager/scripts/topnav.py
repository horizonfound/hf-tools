"""The Assistant, by Horizon Found."""

import html
import re
from datetime import date
from urllib.parse import parse_qs, quote

MAIN = (("Home", "/home"), ("Post kits", "/make-posts"), ("Single posts", "/single-posts"), ("Calendar", "/calendar"),
        ("Grid", "/calendar?view=grid"), ("Library", "/library"))
SHOOT = ("Post kit", "Ideas", "Reels", "Carousel", "Stories")
WORDS = {"main": "Main", "shoot": "This shoot"}
NO_BAR = ("/", "/home")

CSS = """
html{scrollbar-gutter:stable}
.nv{position:relative;width:min(1100px,calc(100vw - 48px));left:50%;transform:translateX(-50%);font:12px/1.5 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.04em;color:#16161A;margin:0 0 22px}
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
@media (min-width:701px) and (max-width:860px){.nv-top{grid-template-columns:1fr auto;row-gap:8px}.nv-links{grid-column:1/-1;grid-row:2;justify-content:flex-start}}
@media (max-width:480px){.nv-top{grid-template-columns:auto minmax(0,1fr)}.nv-date{white-space:normal}}
.nv-top{box-sizing:border-box;height:58px;padding:22px 0 8px;align-items:center}@media (max-width:860px){.nv-top{height:auto}}
.nv+.bar,.nv+.top,.nv+.top+.crumb,.nv+.bar+nav.crumbs{display:none!important}
"""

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
    try:
        import single_posts
        if single_posts.is_standing_name(name):
            return "single"
    except Exception:
        pass
    try:
        import arrange
        import vault
        k = arrange.kit_by_name(name)
        if k is not None and vault.is_vault(k):
            return "vault"
        import kit as kitmod
        if k is not None and kitmod.is_single(kitmod.load_rec(k)) and not arrange.sheet_rows(k):
            return "single"
    except Exception:
        pass
    return "shoot"


def where(path, query):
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
        kit, row = m.group(1), "Post kit"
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
    except Exception:
        pass
    name = look.kit_shown(kit)
    try:
        import arrange
        import kit as kitmod
        k = arrange.kit_by_name(kit)
        if k is not None:
            name = kitmod.shown_name(k) or name
    except Exception:
        pass
    return (f"<nav class='nv-shoot' aria-label='{WORDS['shoot']}'><span class='nv-sn'><img src='/kit-cover?kit={html.escape(q, quote=True)}&amp;i=1' alt=''>"
            f"{html.escape(name.upper())}</span>" + "".join(_link(x, go[x], x == on) for x in SHOOT) + "</nav>")


def bar(on, kit=None, row=None, pad="0", calendar=False, tall=False):
    links = "".join(_link(label, href, label == on, f" data-v='{'grid' if label == 'Grid' else 'cal'}'" if calendar and label in ("Calendar", "Grid") else "")
                    for label, href in MAIN)
    up = " style='margin-top:-22px'" if on in ("Calendar", "Grid") or tall else ""
    h = (f"<div class='nv'{up}><div class='nv-top'><span class='nv-brand'><b>THE ASSISTANT</b> by Horizon Found</span>"
         f"<nav class='nv-links' aria-label='{WORDS['main']}'>{links}</nav><span class='nv-date'>{html.escape(today_words())}</span></div>")
    if kit and row:
        h += shoot_row(kit, row)
    if calendar:
        h += f"<script>{CAL_JS}</script>"
    return h + "</div>"


def report_bar(base):
    links = "".join(f"<a href='{html.escape(base + href, quote=True)}'>{html.escape(label)}</a>" for label, href in MAIN) if base else ""
    return (f"<div class='nv'><div class='nv-top'><span class='nv-brand'><b>THE ASSISTANT</b> by Horizon Found</span>"
            f"<nav class='nv-links' aria-label='{WORDS['main']}'>{links}</nav><span class='nv-date' id='nvDate'></span></div></div>"
            "<script>document.getElementById('nvDate').textContent=new Date().toLocaleDateString('en-US',{weekday:'long',month:'long',day:'numeric'})</script>")


def page(path, query, body):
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
        text = text[:m.end()] + bar(on, kit, row, pad, calendar=path == "/calendar", tall=path == "/single-ideas") + text[m.end():]
        i = text.find("</head>")
        same = (".wrap{max-width:1132px}" if path in ("/calendar", "/single-ideas")
                else (".nv-shoot{border-bottom:0;position:relative}.nv-shoot::after{content:'';position:absolute;left:50%;bottom:0;height:1px;"
                      "width:min(1320px,calc(100vw - 47px));transform:translateX(-50%);background:#DCD6CC}") if path == "/design.html" else "")
        import two_looks
        if path in ("/reel.html", "/talking.html", "/design.html", "/arrange.html"):
            same += two_looks.SHOOT
        elif path == "/single-ideas":
            same = two_looks.SINGLE_IDEAS
        elif path in ("/make-posts", "/single-posts", "/calendar", "/library"):
            same += two_looks.MAIN
        elif path == "/backups":
            same += two_looks.BACKUPS
        style = f"<style id='nvCss'>{CSS}{same}</style>"
        text = text[:i] + style + text[i:] if i >= 0 else style + text
        return two_looks.dress(text, path).encode("utf-8")
    except Exception:
        return body
