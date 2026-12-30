#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import re
import unicodedata

ID = re.compile(r"v[1-9][0-9]{0,3}")
FIRST_ID = "v1"
NAME_MAX = 60
MOST = 99

NO_NAME = "Give the reel a name."
GONE = "That reel isn't there anymore."
NAME_TAKEN = "Another reel of this shoot already has that name. Give this one a different name."
TOO_MANY = f"A shoot keeps up to {MOST} reels. Rename one you're done with and use it again."


class Wrong(Exception):
    pass


def clean_name(v):
    if not isinstance(v, str):
        return ""
    v = unicodedata.normalize("NFC", v)
    v = "".join(" " if unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") else c for c in v)
    v = re.sub(r"\s+", " ", v).strip()
    if len(v) <= NAME_MAX:
        return v
    return cut_name(v, NAME_MAX)


SMALL_WORDS = {"a", "an", "the", "of", "and", "or", "to", "for", "with", "in", "on", "at", "by", "from", "into",
               "her", "his", "their", "my", "your", "our", "its", "&"}


def cut_name(v, most):
    cut = v[:most + 1]
    cut = cut[:cut.rfind(" ")] if " " in cut and len(v) > most else cut[:most]
    words = cut.split(" ")
    while len(words) > 1 and words[-1].strip(",;:-\u2013\u2014").casefold() in SMALL_WORDS | {""}:
        words.pop()
    return " ".join(words).rstrip(" ,;:-\u2013\u2014") or v[:most].strip()


def _entries(rec):
    out, seen = [], set()
    got = rec.get("versions") if isinstance(rec, dict) else None
    for v in got if isinstance(got, list) else []:
        if not isinstance(v, dict) or not isinstance(v.get("id"), str) or not ID.fullmatch(v["id"]) or v["id"] in seen:
            continue
        if not clean_name(v.get("name")):
            continue
        seen.add(v["id"])
        out.append(v)
    return out


def several(rec):
    return bool(_entries(rec))


def listed(rec, first):
    got = _entries(rec)
    if not got:
        return [{"id": FIRST_ID, "name": first}]
    return [{"id": v["id"], "name": clean_name(v["name"])} for v in got]


def current(rec, first=""):
    got = _entries(rec)
    if not got:
        return FIRST_ID
    cur = rec.get("current")
    return cur if isinstance(cur, str) and any(v["id"] == cur for v in got) else got[0]["id"]


def info(rec, first):
    return {"versions": listed(rec, first), "current": current(rec, first)}


def name_of(rec, vid, first):
    return next((v["name"] for v in listed(rec, first) if v["id"] == vid), "")


def find(rec, words, first, what="reel"):
    vs = listed(rec, first)
    w = clean_name(words).casefold()
    names = ", ".join(f"\"{v['name']}\"" for v in vs)
    if not w:
        return None, f"which {what}? This shoot has: {names}."
    for v in vs:
        if v["id"] == w or v["name"].casefold() == w:
            return v["id"], None
    hits = [v for v in vs if w in v["name"].casefold()]
    if len(hits) == 1:
        return hits[0]["id"], None
    if hits:
        return None, f"\"{clean_name(words)}\" fits more than one {what}. This shoot has: {names}."
    return None, f"there's no {what} called \"{clean_name(words)}\" for this shoot. It has: {names}."


def _begin(rec, first):
    if not several(rec):
        keep = rec.get("versions") if isinstance(rec.get("versions"), list) else []
        rec["versions"] = [{"id": FIRST_ID, "name": first}] + [v for v in keep if v is not None]
        rec["current"] = FIRST_ID
    rec["current"] = current(rec, first)
    return {v["id"]: v for v in _entries(rec)}


def _stash(rec, by, live):
    cur = rec["current"]
    by[cur]["data"] = {k: rec.pop(k) for k in list(live(rec)) if k in rec}


def _bring(rec, by, to, live):
    data = by[to].pop("data", None)
    data = data if isinstance(data, dict) else {}
    allowed = set(live(data)) if callable(live) else set(data)
    for k, v in data.items():
        if k in allowed:
            rec[k] = v
    rec["current"] = to


def switch(rec, to, live, first):
    if not isinstance(to, str) or to not in {v["id"] for v in listed(rec, first)}:
        raise Wrong(GONE)
    if to == current(rec, first):
        return False
    by = _begin(rec, first)
    _stash(rec, by, live)
    _bring(rec, by, to, live)
    return True


def new(rec, live, fresh, first, word, name="", as_id=None):
    by = _begin(rec, first)
    vs = _entries(rec)
    if len(vs) >= MOST:
        raise Wrong(TOO_MANY)
    taken = {clean_name(v["name"]).casefold() for v in vs}
    name = clean_name(name)
    if name and name.casefold() in taken:
        raise Wrong(NAME_TAKEN)
    k = len(vs) + 1
    while not name and f"{word} {k}".casefold() in taken:
        k += 1
    nid = "v%d" % (1 + max(int(v["id"][1:]) for v in vs))
    if as_id is not None:
        if not isinstance(as_id, str) or not ID.fullmatch(as_id) or any(v["id"] == as_id for v in vs):
            raise Wrong(GONE)
        nid = as_id
    if not ID.fullmatch(nid):
        raise Wrong(TOO_MANY)
    start = fresh(rec)
    _stash(rec, by, live)
    rec["versions"].append({"id": nid, "name": name or f"{word} {k}"})
    rec.update(start)
    rec["current"] = nid
    return nid


def rename(rec, vid, name, first):
    name = clean_name(name)
    if not isinstance(vid, str) or vid not in {v["id"] for v in listed(rec, first)} or not name:
        raise Wrong(NO_NAME)
    if name == name_of(rec, vid, first):
        return False
    if any(v["id"] != vid and v["name"].casefold() == name.casefold() for v in listed(rec, first)):
        raise Wrong(NAME_TAKEN)
    by = _begin(rec, first)
    by[vid]["name"] = name
    return True


def op(rec, ask, live, fresh, first, word):
    if not isinstance(ask, dict) or set(ask) - {"op", "id", "name"}:
        raise Wrong("")
    what = ask.get("op")
    if "name" in ask and not isinstance(ask["name"], str):
        raise Wrong("")
    if "id" in ask and not (isinstance(ask["id"], str) and ID.fullmatch(ask["id"])):
        raise Wrong("")
    if what == "new":
        if "id" in ask:
            raise Wrong("")
        new(rec, live, fresh, first, word, ask.get("name") or "")
        return True
    if what == "switch":
        if "name" in ask:
            raise Wrong("")
        return switch(rec, ask.get("id"), live, first)
    if what == "rename":
        return rename(rec, ask.get("id"), ask.get("name"), first)
    raise Wrong("")


def data_of(rec, vid, live, first):
    if vid == current(rec, first):
        return {k: rec[k] for k in live(rec) if k in rec}
    v = next((v for v in _entries(rec) if v["id"] == vid), None)
    d = v.get("data") if v else None
    return d if isinstance(d, dict) else {}


def each(rec, live, first):
    cur = current(rec, first)
    yield cur, rec
    for v in _entries(rec):
        if v["id"] != cur and isinstance(v.get("data"), dict):
            yield v["id"], v["data"]


class turned:

    def __init__(self, rec, vid, live, first):
        self.rec, self.vid, self.live, self.first = rec, vid, live, first
        self.back = None

    def __enter__(self):
        cur = current(self.rec, self.first)
        if self.vid != cur:
            if self.vid not in {v["id"] for v in listed(self.rec, self.first)}:
                raise Wrong(GONE)
            self.back = cur
            switch(self.rec, self.vid, self.live, self.first)
        return self.rec

    def __exit__(self, *exc):
        if self.back is not None:
            switch(self.rec, self.back, self.live, self.first)
        return False
