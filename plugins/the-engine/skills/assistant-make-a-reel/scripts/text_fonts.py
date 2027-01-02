#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import os
import struct
from pathlib import Path

SHIPPED = Path(__file__).resolve().parents[3] / "shared" / "fonts"
MAC = Path("/System/Library/Fonts")
LOOKS = {
    "clean": ((MAC / "HelveticaNeue.ttc", "HelveticaNeue-Bold"), 1.0, False, "Inter-Bold"),
    "bold": ((MAC / "HelveticaNeue.ttc", "HelveticaNeue-Bold"), 1.08, True, "Inter-Bold"),
    "type": ((MAC / "Supplemental" / "AmericanTypewriter.ttc", "AmericanTypewriter-Semibold"), 0.9, False, None),
    "hand": ((MAC / "Supplemental" / "SnellRoundhand.ttc", "SnellRoundhand"), 1.36, False, None),
}
WORDS = {
    "avenir": ((MAC / "Avenir Next.ttc", "AvenirNext-Bold"), 1.0, False, "Inter-Bold"),
    "helvetica": ((MAC / "HelveticaNeue.ttc", "HelveticaNeue-Bold"), 1.0, False, "Inter-Bold"),
    "georgia": ((MAC / "Supplemental" / "Georgia Bold.ttf", "Georgia-Bold"), 1.0, False, None),
}
PC = {"clean": "arialbd.ttf", "bold": "arialbd.ttf", "type": "courbd.ttf", "hand": "segoesc.ttf", "avenir": "arialbd.ttf", "helvetica": "arialbd.ttf", "georgia": "georgiab.ttf"}


def _pc_fonts():
    return Path(os.environ.get("WINDIR") or os.environ.get("SystemRoot") or "C:\\Windows") / "Fonts" if os.name == "nt" else None


def _sum(data):
    data += b"\0" * (-len(data) % 4)
    return sum(struct.unpack(">%dI" % (len(data) // 4), data)) & 0xFFFFFFFF


def _tables(data, at):
    n = struct.unpack(">H", data[at + 4:at + 6])[0]
    return [struct.unpack(">4sIII", data[at + 12 + 16 * i:at + 28 + 16 * i]) for i in range(n)]


def _ps_name(data, at):
    for tag, _c, off, _l in _tables(data, at):
        if tag != b"name":
            continue
        count, strings = struct.unpack(">HH", data[off + 2:off + 6])
        for i in range(count):
            pid, _e, _lang, nid, length, where = struct.unpack(">6H", data[off + 6 + 12 * i:off + 18 + 12 * i])
            if nid == 6:
                raw = data[off + strings + where:off + strings + where + length]
                return raw.decode("utf-16-be" if pid in (0, 3) else "latin-1", "replace")
    return ""


def one_face(path, face):
    data = Path(path).read_bytes()
    starts = [0]
    if data[:4] == b"ttcf":
        starts = struct.unpack(">%dI" % struct.unpack(">I", data[8:12])[0], data[12:12 + 4 * struct.unpack(">I", data[8:12])[0]])
    for at in starts:
        if _ps_name(data, at) != face:
            continue
        tables = _tables(data, at)
        head, body, off = data[at:at + 12], b"", 12 + 16 * len(tables)
        index, fix = b"", None
        for tag, check, where, length in tables:
            index += struct.pack(">4sIII", tag, check, off + len(body), length)
            part = data[where:where + length]
            if tag == b"head" and length >= 12:
                fix, part = off + len(body) + 8, part[:8] + b"\0\0\0\0" + part[12:]
            body += part + b"\0" * (-length % 4)
        out = head + index + body
        if fix:
            out = out[:fix] + struct.pack(">I", (0xB1B0AFBA - _sum(out)) & 0xFFFFFFFF) + out[fix + 4:]
        return out
    return None


def find(name):
    look = LOOKS.get(name) or WORDS.get(name)
    try:
        if look:
            (src, face), size, caps, other = look
            pc = _pc_fonts()
            if pc is not None and (pc / PC[name]).is_file():
                return PC[name], (pc / PC[name]).read_bytes(), size, caps
            if src.is_file():
                data = one_face(src, face)
                if data:
                    return face + ".ttf", data, size, caps
            f = SHIPPED / f"{other}.ttf"
            return (f.name, f.read_bytes(), size, caps) if other and f.is_file() else None
        stem = str(name).replace(" ", "")
        for f in (SHIPPED / f"{stem}-Regular.ttf", SHIPPED / f"{stem}.ttf"):
            if f.is_file():
                return f.name, f.read_bytes(), 1.0, False
    except (OSError, struct.error, ValueError):
        return None
    return None


def carry(plan, part, dest, native=str):
    texts = [t for t in plan.get("texts") or [] if isinstance(t, dict)]
    got, out = {}, []

    def one(name):
        if name not in got:
            f = find(name)
            got[name] = None
            if f:
                try:
                    (Path(part) / "fonts").mkdir(exist_ok=True)
                    (Path(part) / "fonts" / f[0]).write_bytes(f[1])
                    got[name] = (native(Path(dest) / "fonts" / f[0]), f[2], f[3])
                except OSError:
                    pass
        return got[name]
    hook = plan.get("hook")
    if isinstance(hook, dict) and isinstance(hook.get("look"), dict):
        name = hook["look"].get("font")
        g = one(name if name in WORDS else "avenir")
        plan = dict(plan, hook=dict(hook, font_file=g[0] if g else None))
    if not texts:
        return plan
    for t in texts:
        name = t.get("font") or plan.get("text_font") or "clean"
        g = one(name)
        caps = bool(g[2]) if g else bool((LOOKS.get(name) or (0, 0, False))[2])
        out.append(dict(t, text=str(t.get("text") or "").upper() if caps else t.get("text"), font_file=g[0] if g else None, font_size=g[1] if g else 1.0))
    return dict(plan, texts=out)
