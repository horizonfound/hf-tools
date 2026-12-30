#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

PRODUCT = "The Assistant"
MAKER = "by Horizon Found"
COURSE_URL = ""


def own_name():
    try:
        import studio_file
        n = (studio_file.load().get("name") or "").strip()
        return n or None
    except Exception:
        return None


def name():
    return own_name() or PRODUCT


def the_name():
    n = own_name()
    if n:
        return n
    return ("the " + PRODUCT[4:]) if PRODUCT.lower().startswith("the ") else PRODUCT


def short():
    n = own_name()
    if n:
        return n
    return PRODUCT[4:] if PRODUCT.lower().startswith("the ") else PRODUCT


def title(page=None):
    return f"{page} · {name()}" if page else name()


def bar():
    import html
    n = own_name()
    if n:
        return f"<span class='brand'><b>{html.escape(n)}</b><small>{html.escape(PRODUCT)} {MAKER}</small></span>"
    return f"<span class='brand'><b>{html.escape(PRODUCT)}</b><small>{MAKER}</small></span>"


if __name__ == "__main__":
    print(name())


EDITING_QUEUE = False
