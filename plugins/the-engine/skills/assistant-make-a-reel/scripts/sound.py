#!/usr/bin/env python3
"""A song's length, and its sound as plain samples.

    python3 sound.py <song> [<song> ...]            how long each is, and how this computer can hear it
    python3 sound.py --extract <video> <out.m4a>    the sound of a video or screen recording, as a song file
    python3 sound.py --lead-in <song> [<song> ...]  where the music really starts

A song is only ever read, never changed.
"""
import array
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

WINDOWS = os.name == "nt"
LONGEST_SONG = 15 * 60
LONGEST_VIDEO = 60 * 60
AFCONVERT_TIMEOUT = 600
VIDEO_ENDINGS = (".mov", ".mp4", ".m4v")


def _id3_end(head):
    if len(head) >= 10 and head[:3] == b"ID3":
        size = ((head[6] & 0x7F) << 21) | ((head[7] & 0x7F) << 14) | ((head[8] & 0x7F) << 7) | (head[9] & 0x7F)
        return 10 + size + (10 if head[5] & 0x10 else 0)
    return 0


def _is_adts(b, p=0):
    return len(b) >= p + 2 and b[p] == 0xFF and (b[p + 1] & 0xF6) == 0xF0


def _is_mpa(b, p=0):
    return len(b) >= p + 2 and b[p] == 0xFF and (b[p + 1] & 0xE0) == 0xE0 and (b[p + 1] >> 1) & 3 != 0


def real_kind(path):
    try:
        with open(path, "rb") as f:
            head = f.read(16)
            skip = _id3_end(head)
            after = head
            if skip:
                f.seek(skip)
                after = f.read(16)
    except OSError:
        return None
    if head[4:8] == b"ftyp":
        return ".m4a"
    if head[:4] in (b"RIFF", b"RF64", b"BW64"):
        return ".wav"
    if head[:4] == b"FORM":
        return ".aiff"
    if head[:4] == b"fLaC" or after[:4] == b"fLaC":
        return ".flac"
    if skip:
        return ".aac" if _is_adts(after) else ".mp3"
    if _is_adts(head):
        return ".aac"
    if _is_mpa(head):
        return ".mp3"
    return None


def _wants_alias(path, kind):
    p = str(path).lower()
    return bool(kind) and not p.endswith(kind) and not (kind == ".aiff" and p.endswith((".aif", ".aifc")))


def duration(path):
    try:
        kind = real_kind(path)
        reader = {".m4a": _mp4_duration, ".mp3": _mp3_duration, ".wav": _wav_duration, ".aiff": _aiff_duration,
                  ".flac": _flac_duration, ".aac": _adts_duration}.get(kind)
        d = reader(str(path)) if reader else None
        return float(d) if d and d > 0 and math.isfinite(d) else None
    except Exception:
        return None


def _file_boxes(f, start, end):
    pos = start
    while pos + 8 <= end:
        f.seek(pos)
        hdr = f.read(8)
        if len(hdr) < 8:
            return
        size, kind = struct.unpack(">I4s", hdr)
        head = 8
        if size == 1:
            big = f.read(8)
            if len(big) < 8:
                return
            size, head = struct.unpack(">Q", big)[0], 16
        elif size == 0:
            size = end - pos
        if size < head or pos + size > end:
            return
        yield kind, pos + head, pos + size
        pos += size


def _boxes(b, start, end):
    pos = start
    while pos + 8 <= end:
        size, kind = struct.unpack_from(">I4s", b, pos)
        head = 8
        if size == 1:
            if pos + 16 > end:
                return
            size, head = struct.unpack_from(">Q", b, pos + 8)[0], 16
        elif size == 0:
            size = end - pos
        if size < head or pos + size > end:
            return
        yield kind, pos + head, pos + size
        pos += size


def _child(b, s, e, kind):
    return next(((cs, ce) for k, cs, ce in _boxes(b, s, e) if k == kind), None)


def _scale_and_length(b, s):
    if b[s] == 1:
        scale, dur = struct.unpack_from(">IQ", b, s + 20)
        unknown = dur == 0xFFFFFFFFFFFFFFFF
    else:
        scale, dur = struct.unpack_from(">II", b, s + 12)
        unknown = dur == 0xFFFFFFFF
    return scale, (None if unknown else dur)


def _edits(b, s, e):
    out = []
    version = b[s]
    n = struct.unpack_from(">I", b, s + 4)[0]
    p = s + 8
    for _ in range(min(n, 1000)):
        if version == 1:
            if p + 20 > e:
                break
            seg, media = struct.unpack_from(">Qq", b, p)
            p += 20
        else:
            if p + 12 > e:
                break
            seg, media = struct.unpack_from(">Ii", b, p)
            p += 12
        out.append((seg, media))
    return out


def _itunes_samples(b):
    for k, s, e in _boxes(b, 0, len(b)):
        if k != b"udta":
            continue
        meta = _child(b, s, e, b"meta")
        if not meta:
            continue
        ilst = _child(b, meta[0] + 4, meta[1], b"ilst")
        for k2, s2, e2 in _boxes(b, *ilst) if ilst else []:
            if k2 != b"----":
                continue
            name = _child(b, s2, e2, b"name")
            data = _child(b, s2, e2, b"data")
            if name and data and b[name[0] + 4:name[1]] == b"iTunSMPB":
                words = b[data[0] + 8:data[1]].decode("latin-1").split()
                try:
                    return int(words[3], 16) or None
                except (IndexError, ValueError):
                    return None
    return None


def _fragments_length(f, size, track_id, default_dur):
    total = 0
    for k, s, e in _file_boxes(f, 0, size):
        if k != b"moof" or e - s > 16 * 1024 * 1024:
            continue
        f.seek(s)
        b = f.read(e - s)
        for k2, s2, e2 in _boxes(b, 0, len(b)):
            if k2 != b"traf":
                continue
            tfhd = _child(b, s2, e2, b"tfhd")
            if not tfhd:
                continue
            flags = int.from_bytes(b[tfhd[0] + 1:tfhd[0] + 4], "big")
            if struct.unpack_from(">I", b, tfhd[0] + 4)[0] != track_id:
                continue
            p, dflt = tfhd[0] + 8, default_dur
            p += 8 if flags & 0x01 else 0
            p += 4 if flags & 0x02 else 0
            if flags & 0x08:
                dflt = struct.unpack_from(">I", b, p)[0]
            for k3, s3, e3 in _boxes(b, s2, e2):
                if k3 != b"trun":
                    continue
                tflags = int.from_bytes(b[s3 + 1:s3 + 4], "big")
                count = struct.unpack_from(">I", b, s3 + 4)[0]
                q = s3 + 8 + (4 if tflags & 0x01 else 0) + (4 if tflags & 0x04 else 0)
                if not tflags & 0x100:
                    total += count * (dflt or 0)
                    continue
                step = 4 * sum(1 for bit in (0x100, 0x200, 0x400, 0x800) if tflags & bit)
                for i in range(min(count, (e3 - q) // max(1, step))):
                    total += struct.unpack_from(">I", b, q + i * step)[0]
    return total


def _mp4_duration(path):
    with open(path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        moov = next(((s, e) for k, s, e in _file_boxes(f, 0, size) if k == b"moov"), None)
        if not moov or moov[1] - moov[0] > 64 * 1024 * 1024:
            return None
        f.seek(moov[0])
        b = f.read(moov[1] - moov[0])
        movie_scale = movie_len = None
        fragments = None
        trex = {}
        track = None
        for k, s, e in _boxes(b, 0, len(b)):
            if k == b"mvhd":
                movie_scale, movie_len = _scale_and_length(b, s)
            elif k == b"mvex":
                for k2, s2, e2 in _boxes(b, s, e):
                    if k2 == b"mehd":
                        fragments = struct.unpack_from(">Q" if b[s2] == 1 else ">I", b, s2 + 4)[0]
                    elif k2 == b"trex":
                        tid, _, dur = struct.unpack_from(">III", b, s2 + 4)
                        trex[tid] = dur
            elif k == b"trak" and track is None:
                mdia = _child(b, s, e, b"mdia")
                hdlr = _child(b, mdia[0], mdia[1], b"hdlr") if mdia else None
                if not hdlr or b[hdlr[0] + 8:hdlr[0] + 12] != b"soun":
                    continue
                mdhd = _child(b, mdia[0], mdia[1], b"mdhd")
                tkhd = _child(b, s, e, b"tkhd")
                tid = struct.unpack_from(">I", b, tkhd[0] + (20 if b[tkhd[0]] == 1 else 12))[0] if tkhd else None
                edts = _child(b, s, e, b"edts")
                elst = _child(b, edts[0], edts[1], b"elst") if edts else None
                scale, length = _scale_and_length(b, mdhd[0]) if mdhd else (None, None)
                track = (scale, length, _edits(b, elst[0], elst[1]) if elst else [], tid)
        if trex or fragments is not None:
            if fragments and movie_scale:
                return fragments / movie_scale
            if track and track[0] and track[3] is not None:
                summed = (track[1] or 0) + _fragments_length(f, size, track[3], trex.get(track[3]))
                if summed:
                    return summed / track[0]
    if track:
        scale, length, edits, _ = track
        if edits and movie_scale and any(m >= 0 for _, m in edits) and sum(seg for seg, _ in edits):
            return sum(seg for seg, _ in edits) / movie_scale
        played = _itunes_samples(b)
        if played and scale:
            return played / scale
        if scale and length:
            return length / scale
    if movie_scale and movie_len:
        return movie_len / movie_scale
    if movie_scale and fragments:
        return fragments / movie_scale
    return None


_MPA_BITRATES = {
    (True, 1): (32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448),
    (True, 2): (32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384),
    (True, 3): (32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320),
    (False, 1): (32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256),
    (False, 2): (8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160),
    (False, 3): (8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160),
}
_MPA_RATES = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}


def _mpa_frame(b, p):
    if p + 4 > len(b) or not _is_mpa(b, p):
        return None
    ver = (b[p + 1] >> 3) & 3
    layer = 4 - ((b[p + 1] >> 1) & 3)
    br_i, sr_i = b[p + 2] >> 4, (b[p + 2] >> 2) & 3
    if ver == 1 or br_i in (0, 15) or sr_i == 3:
        return None
    mpeg1 = ver == 3
    rate = _MPA_RATES[ver][sr_i]
    bitrate = _MPA_BITRATES[(mpeg1, layer)][br_i - 1] * 1000
    pad = (b[p + 2] >> 1) & 1
    if layer == 1:
        size, samples = (12 * bitrate // rate + pad) * 4, 384
    elif layer == 2 or mpeg1:
        size, samples = 144 * bitrate // rate + pad, 1152
    else:
        size, samples = 72 * bitrate // rate + pad, 576
    mono = (b[p + 3] >> 6) == 3
    return size, samples, rate, bitrate, mpeg1, mono


def _first_frame(b, start):
    p, end = start, min(len(b), start + 256 * 1024)
    while p < end:
        p = b.find(b"\xff", p, end)
        if p < 0:
            return None, None
        h = _mpa_frame(b, p)
        if h:
            nxt = _mpa_frame(b, p + h[0])
            if p + h[0] >= len(b) or (nxt and nxt[2] == h[2] and nxt[4] == h[4]):
                return p, h
        p += 1
    return None, None


def _mp3_duration(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        b = f.read(min(size, 1024 * 1024))
    start = _id3_end(b[:10])
    if start > len(b) - 4096 and len(b) < size:
        with open(path, "rb") as f:
            b = f.read(min(size, start + 1024 * 1024))
    p, h = _first_frame(b, start)
    if p is None:
        return None
    flen, spf, rate, bitrate, mpeg1, mono = h
    side = (17 if mono else 32) if mpeg1 else (9 if mono else 17)
    x = p + 4 + side
    if b[x:x + 4] in (b"Xing", b"Info"):
        flags = struct.unpack_from(">I", b, x + 4)[0]
        if flags & 1:
            frames = struct.unpack_from(">I", b, x + 8)[0]
            return frames * spf / rate
    v = p + 4 + 32
    if b[v:v + 4] == b"VBRI":
        frames = struct.unpack_from(">I", b, v + 14)[0]
        return frames * spf / rate
    q, n, rates = p, 0, set()
    while n < 40:
        fh = _mpa_frame(b, q)
        if not fh:
            break
        rates.add(fh[3])
        q += fh[0]
        n += 1
    tail = 0
    if size >= 128:
        with open(path, "rb") as f:
            f.seek(size - 128)
            tail = 128 if f.read(3) == b"TAG" else 0
    if len(rates) == 1 and n >= 2:
        return (size - p - tail) * 8 / bitrate
    if len(b) < size:
        with open(path, "rb") as f:
            b = f.read(min(size, 64 * 1024 * 1024))
    q, samples = p, 0
    while True:
        fh = _mpa_frame(b, q)
        if not fh:
            break
        samples += fh[1]
        q += fh[0]
    if samples and len(b) < size:
        samples = samples * (size - p) / max(1, q - p)
    return samples / rate if samples else None


def _wav_layout(f, size):
    f.seek(0)
    head = f.read(12)
    if head[:4] not in (b"RIFF", b"RF64", b"BW64") or head[8:12] != b"WAVE":
        return None
    fmt = None
    pos = 12
    while pos + 8 <= size:
        f.seek(pos)
        cid, n = struct.unpack("<4sI", f.read(8))
        if cid == b"fmt ":
            body = f.read(min(n, 40))
            code, ch, rate, per_second, align, bits = struct.unpack_from("<HHIIHH", body, 0)
            if code == 0xFFFE and len(body) >= 26:
                code = struct.unpack_from("<H", body, 24)[0]
            fmt = (code, ch, rate, bits, align, per_second)
        elif cid == b"data" and fmt:
            start = pos + 8
            data = size - start if n in (0, 0xFFFFFFFF) else min(n, size - start)
            return fmt + (start, data)
        pos += 8 + n + (n & 1)
    return None


def _wav_duration(path):
    try:
        with wave.open(path, "rb") as w:
            return w.getnframes() / w.getframerate()
    except (wave.Error, EOFError, RuntimeError, struct.error, ZeroDivisionError):
        pass
    with open(path, "rb") as f:
        lay = _wav_layout(f, os.fstat(f.fileno()).st_size)
    if not lay:
        return None
    code, ch, rate, bits, align, per_second, start, data = lay
    if code in (1, 3) and rate and align:
        return (data // align) / rate
    return data / per_second if per_second else None


def _ext80(b):
    if len(b) < 10:
        return 0.0
    exp = ((b[0] & 0x7F) << 8) | b[1]
    mant = int.from_bytes(b[2:10], "big")
    if (exp == 0 and mant == 0) or exp == 0x7FFF:
        return 0.0
    try:
        v = (-1 if b[0] & 0x80 else 1) * math.ldexp(mant, exp - 16383 - 63)
    except OverflowError:
        return 0.0
    return v if math.isfinite(v) and 0 < v < 10_000_000 else 0.0


def _aiff_layout(f, size):
    f.seek(0)
    head = f.read(12)
    if head[:4] != b"FORM" or head[8:12] not in (b"AIFF", b"AIFC"):
        return None
    comm = ssnd = None
    pos = 12
    while pos + 8 <= size:
        f.seek(pos)
        cid, n = struct.unpack(">4sI", f.read(8))
        if cid == b"COMM":
            body = f.read(min(n, 64))
            ch, frames, bits = struct.unpack_from(">HIH", body, 0)
            rate = _ext80(body[8:18])
            comp = body[18:22] if head[8:12] == b"AIFC" and len(body) >= 22 else b"NONE"
            comm = (ch, frames, bits, rate, comp)
        elif cid == b"SSND":
            off = struct.unpack(">I", f.read(4))[0]
            ssnd = (pos + 16 + off, min(n - 8 - off, size - (pos + 16 + off)))
        pos += 8 + n + (n & 1)
    if not comm:
        return None
    return comm + (ssnd or (0, 0))


def _aiff_duration(path):
    with open(path, "rb") as f:
        lay = _aiff_layout(f, os.fstat(f.fileno()).st_size)
    if not lay or not lay[3]:
        return None
    return lay[1] / lay[3]


def _flac_duration(path):
    with open(path, "rb") as f:
        head = f.read(16)
        f.seek(_id3_end(head))
        if f.read(4) != b"fLaC":
            return None
        f.read(4)
        si = f.read(34)
    x = int.from_bytes(si[10:18], "big")
    rate, total = x >> 44, x & ((1 << 36) - 1)
    return total / rate if rate and total else None


_ADTS_RATES = (96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000, 7350)


def _adts_duration(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        b = f.read(min(size, 64 * 1024 * 1024))
    p = _id3_end(b[:10])
    samples, rate = 0, None
    while p + 7 <= len(b) and _is_adts(b, p):
        sr_i = (b[p + 2] >> 2) & 0x0F
        if sr_i >= len(_ADTS_RATES):
            break
        rate = _ADTS_RATES[sr_i]
        flen = ((b[p + 3] & 0x03) << 11) | (b[p + 4] << 3) | (b[p + 5] >> 5)
        if flen < 7:
            break
        samples += ((b[p + 6] & 0x03) + 1) * 1024
        p += flen
    if samples and len(b) < size:
        samples = samples * size / max(1, p)
    return samples / rate if rate and samples else None


def _read_wav(path):
    try:
        w = wave.open(str(path), "rb")
    except (wave.Error, EOFError, RuntimeError):
        got = _plain_or_none(str(path), ".wav")
        if not got:
            raise
        raw, layout, ch, rate = got
        return _to_mono16(raw, layout, ch), rate
    with w:
        ch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if width != 2:
        raise ValueError("only 16-bit wav")
    a = array.array("h")
    a.frombytes(raw)
    if sys.byteorder == "big":
        a.byteswap()
    if ch > 1:
        a = array.array("h", (sum(a[i:i + ch]) // ch for i in range(0, len(a) - ch + 1, ch)))
    return a, rate


def _resample(a, rate, want):
    if rate == want:
        return a
    step = rate / want
    out = array.array("h")
    i = 0.0
    n = len(a)
    while i + step <= n:
        lo, hi = int(i), int(i + step)
        seg = a[lo:hi] or a[lo:lo + 1]
        out.append(sum(seg) // len(seg))
        i += step
    return out


def _to_16(raw, kind, channels):
    big = kind.endswith("be")
    width = 1 if kind == "u8" else {"s16": 2, "s24": 3, "s32": 4, "f32": 4, "f64": 8}[kind[:3]]
    raw = raw[:len(raw) - len(raw) % (width * max(1, channels))]
    if kind.startswith("f"):
        a = array.array("f" if width == 4 else "d")
        a.frombytes(raw)
        if big != (sys.byteorder == "big"):
            a.byteswap()
        return array.array("h", (int(max(-1.0, min(1.0, v)) * 32767) for v in a))
    if kind == "u8":
        return array.array("h", ((v - 128) << 8 for v in raw))
    if width > 2:
        keep = bytearray(len(raw) // width * 2)
        hi = 0 if big else width - 2
        keep[0::2] = raw[hi::width]
        keep[1::2] = raw[hi + 1::width]
        raw = bytes(keep)
    a = array.array("h")
    a.frombytes(raw)
    if big != (sys.byteorder == "big"):
        a.byteswap()
    return a


def _to_mono16(raw, kind, channels):
    a = _to_16(raw, kind, channels)
    if channels > 1:
        a = array.array("h", (sum(a[i:i + channels]) // channels for i in range(0, len(a) - channels + 1, channels)))
    return a


def _plain(path, kind):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        if kind == ".wav":
            lay = _wav_layout(f, size)
            if not lay:
                return None
            code, ch, rate, bits, align, _, start, n = lay
            kinds = {(1, 8): "u8", (1, 16): "s16le", (1, 24): "s24le", (1, 32): "s32le", (3, 32): "f32le", (3, 64): "f64le"}
            layout = kinds.get((code, bits))
        else:
            lay = _aiff_layout(f, size)
            if not lay:
                return None
            ch, frames, bits, rate, comp, start, n = lay
            rate = int(round(rate))
            kinds = {(b"NONE", 16): "s16be", (b"twos", 16): "s16be", (b"sowt", 16): "s16le", (b"NONE", 24): "s24be",
                     (b"NONE", 32): "s32be", (b"fl32", 32): "f32be", (b"FL32", 32): "f32be", (b"fl64", 64): "f64be"}
            layout = kinds.get((comp, bits))
        if not layout or not ch or not rate or not n:
            return None
        f.seek(start)
        raw = f.read(min(n, int(LONGEST_SONG * rate * ch * max(1, bits // 8))))
    return raw, layout, ch, rate


_DAMAGED = (struct.error, IndexError, OverflowError, ValueError, EOFError, RuntimeError, ZeroDivisionError)
_DAMAGED_WORDS = "could not read the song (the file looks damaged or only partly downloaded)"


def _plain_or_none(path, kind):
    try:
        return _plain(path, kind)
    except _DAMAGED:
        return None


def _looks_damaged(path, kind):
    try:
        with open(path, "rb") as f:
            size = os.fstat(f.fileno()).st_size
            lay = _wav_layout(f, size) if kind == ".wav" else _aiff_layout(f, size)
    except _DAMAGED:
        return True
    except OSError:
        return False
    return lay is None or (kind == ".aiff" and not lay[3])


def _afconvert_ok():
    return bool(shutil.which("afconvert")) and not os.environ.get("ASSISTANT_NO_AFCONVERT")


def _ffmpegs():
    if os.environ.get("ASSISTANT_NO_FFMPEG"):
        return
    seen = None
    exe = shutil.which("ffmpeg")
    if exe:
        seen = os.path.normcase(os.path.abspath(exe))
        yield exe, "ffmpeg"
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return
    if exe and os.path.isfile(exe) and os.path.normcase(os.path.abspath(exe)) != seen:
        yield exe, "imageio-ffmpeg"


def _run(cmd, timeout=600):
    kw = {"creationflags": 0x08000000} if WINDOWS else {}
    return subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout, **kw)


def _last_line(text):
    lines = [x.strip() for x in (text or "").strip().split("\n") if x.strip()]
    return lines[-1][:160] if lines else ""


def decode(path, rate=11025, video=False):
    path = str(path)
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.close()
    alias_dir = None
    try:
        if _afconvert_ok():
            src = path
            kind = real_kind(path)
            if _wants_alias(path, kind):
                alias_dir = tempfile.mkdtemp()
                src = os.path.join(alias_dir, "song" + kind)
                os.symlink(os.path.abspath(path), src)
            try:
                r = subprocess.run(["afconvert", "-f", "WAVE", "-d", f"LEI16@{rate}", "-c", "1", src, tmp.name],
                                   capture_output=True, encoding="utf-8", errors="replace", timeout=AFCONVERT_TIMEOUT)
            except subprocess.TimeoutExpired:
                return None, "it took too long to read the sound (the file may be damaged, or still copying)"
            if r.returncode == 0 and os.path.getsize(tmp.name) > 44:
                a, got = _read_wav(tmp.name)
                return _resample(a, got, rate), "afconvert"
        for exe, how in _ffmpegs():
            try:
                r = _run([exe, "-v", "error", "-y", "-i", path, "-vn", "-ac", "1", "-ar", str(rate),
                          "-c:a", "pcm_s16le", tmp.name])
            except (OSError, subprocess.TimeoutExpired):
                continue
            if r.returncode == 0 and os.path.getsize(tmp.name) > 44:
                a, got = _read_wav(tmp.name)
                return _resample(a, got, rate), how
        kind = real_kind(path)
        damaged = False
        if kind in (".wav", ".aiff"):
            got = _plain_or_none(path, kind)
            if got:
                raw, layout, ch, src_rate = got
                return _resample(_to_mono16(raw, layout, ch), src_rate, rate), kind[1:]
            damaged = _looks_damaged(path, kind)
        if WINDOWS:
            a, why = _decode_windows(path, rate, video=video)
            if a is not None:
                return a, "windows"
            return None, (_DAMAGED_WORDS if damaged else why)
        if damaged:
            return None, _DAMAGED_WORDS
        return None, "this computer has no way to read that kind of song file (a .wav would work)"
    except (OSError, ValueError, wave.Error, EOFError, subprocess.SubprocessError, RuntimeError) as e:
        return None, f"could not read the song ({e})"
    except _DAMAGED:
        return None, _DAMAGED_WORDS
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass
        if alias_dir:
            shutil.rmtree(alias_dir, ignore_errors=True)


LEAD_NOISE_DB = -50.0
LEAD_GAP = 0.3
LEAD_WITHIN = 12.0
LEAD_LISTEN = 14.0


def silences(samples, rate, noise_db=LEAD_NOISE_DB, least=LEAD_GAP):
    limit = (10.0 ** (noise_db / 20.0)) * 32767.0
    need = max(1, int(least * rate))
    out, run, i = [], 0, 0
    for i, v in enumerate(samples):
        if -limit < v < limit:
            run += 1
        else:
            if run >= need:
                out.append(((i - run) / float(rate), i / float(rate)))
            run = 0
    if run >= need:
        out.append(((len(samples) - run) / float(rate), None))
    return out


QUIET_DB = -35.0
QUIET_BELOW_PEAK = 30.0
QUIET_TALK_PART = 0.95
QUIET_TALK_RANGE = 40.0
QUIET_LEAST = 0.15
QUIET_WINDOW = 0.01
QUIET_TOO_MUCH = 0.9


def quiet_stretches(wav, noise_db=QUIET_DB, least=QUIET_LEAST, window=QUIET_WINDOW, below_peak=QUIET_BELOW_PEAK):
    import wave
    from array import array
    try:
        with wave.open(str(wav), "rb") as f:
            if f.getsampwidth() != 2 or f.getnchannels() < 1 or f.getframerate() <= 0:
                return None
            rate, ch = f.getframerate(), f.getnchannels()
            per = max(1, int(round(window * rate)))
            peaks = []
            while True:
                raw = f.readframes(per * 200)
                if not raw:
                    break
                a = array("h")
                a.frombytes(raw[:len(raw) - (len(raw) % 2)])
                if sys.byteorder == "big":
                    a.byteswap()
                step = per * ch
                for i in range(0, len(a), step):
                    part = a[i:i + step]
                    peaks.append(max(max(part), -min(part)))
    except (OSError, EOFError, wave.Error, ValueError):
        return None
    if not peaks or max(peaks) <= 0:
        return None
    win = per / float(rate)
    floor = max(peaks) * (10.0 ** (-QUIET_TALK_RANGE / 20.0))
    loud = sorted(v for v in peaks if v >= floor and v > 0)
    talk = loud[min(len(loud) - 1, int(QUIET_TALK_PART * len(loud)))]
    top_db = 20.0 * math.log10(talk / 32767.0)
    db = min(float(noise_db), top_db - float(below_peak))
    limit = (10.0 ** (db / 20.0)) * 32767.0
    need = max(1, int(round(least / win)))
    out, run = [], 0
    for i, v in enumerate(peaks):
        if v < limit:
            run += 1
            continue
        if run >= need:
            out.append([round((i - run) * win, 2), round(i * win, 2)])
        run = 0
    if run >= need:
        out.append([round((len(peaks) - run) * win, 2), round(len(peaks) * win, 2)])
    length = len(peaks) * win
    if sum(b - a for a, b in out) > QUIET_TOO_MUCH * length:
        return None
    return {"quiet": out, "db": round(db, 1), "length": round(length, 2)}


def lead_in(path, rate=11025):
    try:
        a, _how = decode(path, rate)
        if a is None:
            return 0.0
        a = a[:int(LEAD_LISTEN * rate)]
        ends = [e for _s, e in silences(a, rate) if e is not None and e <= LEAD_WITHIN]
        return round(ends[-1], 2) if ends else 0.0
    except Exception:
        return 0.0


def _free(path):
    path, n = Path(path), 2
    cand = path
    while cand.exists():
        cand = path.with_name(f"{path.stem} {n}{path.suffix}")
        n += 1
    return cand


def _remove_ours(path):
    try:
        Path(path).unlink()
    except OSError:
        pass


def _scratch(out):
    import threading
    out = Path(out)
    return out.with_name(f".{out.stem}.part-{os.getpid()}-{threading.get_ident()}{out.suffix}")


def _place(src, dst, tries=25):
    if WINDOWS:
        for i in range(tries):
            try:
                os.rename(src, dst)
                return True
            except FileExistsError:
                return False
            except PermissionError:
                if i == tries - 1:
                    raise
                import time
                time.sleep(0.01 * (i + 1))
    try:
        os.link(src, dst)
    except FileExistsError:
        return False
    except OSError:
        if os.path.lexists(dst):
            return False
        os.rename(src, dst)
        return True
    os.unlink(src)
    return True


class exact_name:
    _on = None

    def __enter__(self):
        import threading
        if exact_name._on is None:
            exact_name._on = threading.local()
        self.was = getattr(exact_name._on, "yes", False)
        exact_name._on.yes = True
        return self

    def __exit__(self, *a):
        exact_name._on.yes = self.was
        return False


def _finish(part, out):
    if exact_name._on is not None and getattr(exact_name._on, "yes", False):
        try:
            if _place(part, out):
                return Path(out)
        except OSError:
            pass
        _remove_ours(part)
        return None
    for _ in range(100):
        cand = _free(out)
        try:
            if _place(part, cand):
                return cand
        except OSError:
            break
    _remove_ours(part)
    return None


def extract_audio(video, out, timeout=600):
    video, out = str(video), Path(out)
    if out.exists():
        return None, f"there is already a file called {out.name} there"
    part = _scratch(out)
    _remove_ours(part)
    detail = ""
    timeout = max(1.0, float(timeout))
    if _afconvert_ok():
        try:
            r = subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", video, str(part)],
                               capture_output=True, encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            _remove_ours(part)
            return None, "taking the sound out of that video took too long"
        if r.returncode == 0 and part.is_file() and part.stat().st_size >= 2000:
            done = _finish(part, out)
            if done:
                return done, "afconvert"
            return None, f"there is already a file called {out.name} there"
        _remove_ours(part)
        detail = _last_line(r.stderr)
    for exe, how in _ffmpegs():
        for codec in (["-c:a", "copy"], ["-c:a", "aac", "-b:a", "192k"]):
            if out.exists():
                return None, f"there is already a file called {out.name} there"
            _remove_ours(part)
            try:
                r = _run([exe, "-v", "error", "-n", "-i", video, "-vn", "-map", "0:a:0", *codec, str(part)], timeout=timeout)
            except subprocess.TimeoutExpired:
                _remove_ours(part)
                return None, "taking the sound out of that video took too long"
            except (OSError, subprocess.SubprocessError) as e:
                detail = str(e)
                _remove_ours(part)
                break
            if r.returncode == 0 and part.is_file() and part.stat().st_size >= 2000:
                done = _finish(part, out)
                if done:
                    return done, how
                return None, f"there is already a file called {out.name} there"
            _remove_ours(part)
            detail = _last_line(r.stderr)
            if "matches no streams" in (r.stderr or ""):
                return None, "There's no sound in that video."
    if WINDOWS:
        wav_out = out.with_suffix(".wav")
        wav, why, saving = _extract_windows(video, _scratch(wav_out))
        if wav:
            done = _finish(Path(wav), wav_out)
            if done:
                return done, "windows"
            return None, f"there is already a file called {wav_out.name} there"
        if why == _NO_SOUND:
            return None, "There's no sound in that video."
        if saving:
            return None, f"I heard the sound in that video but couldn't save it as a file ({why})."
        return None, ("I couldn't pull the sound out of that video on this PC (" + why + "). One free add-on "
                      "would do it: tell the Assistant \"set up my PC\". Or use the song itself as a file (mp3, m4a "
                      "or wav).")
    if detail or _afconvert_ok():
        return None, "I couldn't read any sound in that video. " + detail
    return None, ("this computer has no way to pull the sound out of a video yet. Use the song itself as a file "
                  "(mp3, m4a or wav).")


SPEECH_RATE = 16000
SPEECH_PART = 300

SPEECH_JS = r"""
ObjC.import('AVFoundation'); ObjC.import('CoreMedia'); ObjC.import('Foundation'); ObjC.import('unistd');
function C(n) { return $.NSClassFromString(n); }
function run(argv) {
  try {
    var p = argv[0], out = argv[1], rate = parseInt(argv[2]), from = parseInt(argv[3]), secs = parseInt(argv[4]);
    var parent = Number($.getppid());
    var a = C('AVURLAsset').URLAssetWithURLOptions($.NSURL.fileURLWithPath(p), $.NSDictionary.dictionaryWithDictionary({AVURLAssetPreferPreciseDurationAndTimingKey: true}));
    var ts = a.tracksWithMediaType('soun');
    if (!Number(ts.count)) return JSON.stringify({has_audio: false});
    var length = $.CMTimeGetSeconds(ts.objectAtIndex(0).timeRange.duration);
    var err = Ref(), r = C('AVAssetReader').assetReaderWithAssetError(a, err);
    var o = C('AVAssetReaderTrackOutput').assetReaderTrackOutputWithTrackOutputSettings(ts.objectAtIndex(0), $.NSDictionary.dictionaryWithDictionary({
      AVFormatIDKey: 0x6C70636D, AVSampleRateKey: rate, AVNumberOfChannelsKey: 1, AVLinearPCMBitDepthKey: 16,
      AVLinearPCMIsFloatKey: false, AVLinearPCMIsBigEndianKey: false, AVLinearPCMIsNonInterleaved: false}));
    r.addOutput(o);
    r.timeRange = $.CMTimeRangeMake($.CMTimeMake(from, 1), $.CMTimeMake(secs, 1));
    r.startReading;
    var fh = $.NSFileHandle.fileHandleForWritingAtPath(out);
    if (!fh || fh.isNil()) return JSON.stringify({error: 'the sound file could not be opened'});
    fh.seekToEndOfFile;
    var buf = $.NSMutableData.dataWithLength(0), total = 0;
    while (true) {
      if (parent > 1 && Number($.getppid()) !== parent) { r.cancelReading; fh.closeFile; return JSON.stringify({error: 'stopped: the program that asked for it is gone'}); }
      var sb = o.copyNextSampleBuffer;
      if (Number(r.status) !== 1 || !$.CMSampleBufferIsValid(sb)) break;
      var bb = $.CMSampleBufferGetDataBuffer(sb), len = Number($.CMBlockBufferGetDataLength(bb));
      buf.setLength(len);
      $.CMBlockBufferCopyDataBytes(bb, 0, len, buf.mutableBytes);
      fh.writeData(buf);
      total += len;
    }
    fh.closeFile;
    if (Number(r.status) !== 2) return JSON.stringify({error: 'the sound could not be read to the end'});
    return JSON.stringify({has_audio: true, bytes: total, length: length});
  } catch (e) { return JSON.stringify({error: String((e && e.message) || e)}); }
}
"""


def _wav_head(data_bytes, rate):
    return struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", (36 + data_bytes) & 0xFFFFFFFF, b"WAVE", b"fmt ", 16, 1, 1, rate,
                       rate * 2, 2, 16, b"data", data_bytes & 0xFFFFFFFF)


def _speech_reader(video, part, rate, timeout, piece=None):
    scripts = str(Path(__file__).resolve().parent.parent.parent / "studio-manager" / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import json
    import time
    import this_computer
    piece = int(piece or SPEECH_PART)
    end = time.time() + timeout
    with open(part, "wb") as f:
        f.write(_wav_head(0, rate))
    start, wrote, length = 0, 0, None
    while length is None or start < length:
        left = end - time.time()
        if left <= 0:
            return False, "it took too long"
        try:
            got = this_computer.mac_javascript(SPEECH_JS, [str(video), str(part), str(int(rate)), str(start), str(piece)],
                                               timeout=left)
        except subprocess.TimeoutExpired:
            return False, "it took too long"
        except (OSError, subprocess.SubprocessError) as e:
            return False, str(e)
        if got is None:
            return False, "this computer has no AVFoundation"
        code, out, err = got
        try:
            r = json.loads(((out or "").strip().splitlines() or [""])[-1])
        except ValueError:
            return False, _last_line(err) or f"it stopped (exit {code})"
        if not isinstance(r, dict) or r.get("error"):
            return False, str(r.get("error") if isinstance(r, dict) else "an odd answer")
        if r.get("has_audio") is False:
            return False, _NO_SOUND
        wrote += int(r.get("bytes") or 0)
        length = float(r.get("length") or 0)
        start += piece
        if start < length:
            want = 44 + start * int(rate) * 2
            have = os.path.getsize(part)
            with open(part, "r+b") as f:
                if have < want:
                    f.seek(0, 2)
                    f.write(b"\0" * (want - have))
                elif have > want:
                    f.truncate(want)
    data = os.path.getsize(part) - 44
    if wrote <= 0 or data <= 0:
        return False, "the sound came out empty"
    with open(part, "r+b") as f:
        f.write(_wav_head(data, rate))
    return True, ""


NEEDS_ADDON = "this PC needs its free add-on for reading videos first"
ADDON_STOPPED = "Windows won't let the add-on that reads videos run"


def _pretend_pc():
    if not os.environ.get("STUDIO_ADDONS_FOR_TESTS"):
        return False
    import video as vm
    return vm.addons.needed()


def _speech_pc(path, out, rate, timeout):
    import video as vm
    if out.exists():
        return None, f"there is already a file called {out.name} there"
    if not vm._ffmpeg():
        return None, (ADDON_STOPPED if vm.stopped_by_windows() else NEEDS_ADDON)
    part = _scratch(out)
    _remove_ours(part)
    try:
        code, _out, err = vm._ff(["-v", "error", "-y", "-i", path, "-map", "0:a:0", "-vn", "-sn", "-dn",
                                  "-af", "aresample=async=1:first_pts=0", "-ac", "1", "-ar", str(int(rate)),
                                  "-c:a", "pcm_s16le", "-f", "wav", str(part)], max(1.0, float(timeout)))
        if code is None:
            if vm.stopped_by_windows():
                return None, ADDON_STOPPED
            return None, ("getting the talking out of that video took too long" if "too long" in err else
                          "I couldn't get the talking out of that video (" + err[:200] + ")")
        if code != 0 and "matches no streams" in err:
            return None, _NO_SOUND
        if code != 0 or not part.is_file() or not (_wav_duration(str(part)) or 0) > 0:
            return None, "I couldn't read any sound in that video. " + _last_line(err)
        return (out, "ffmpeg") if _place(str(part), str(out)) else (None, f"there is already a file called {out.name} there")
    except OSError as e:
        return None, f"I couldn't get the talking out of that video ({e})"
    finally:
        _remove_ours(part)


def speech_wav(video, out, rate=SPEECH_RATE, timeout=600):
    video, out = str(video), Path(out)
    if WINDOWS or sys.platform != "darwin" or _pretend_pc():
        return _speech_pc(video, out, rate, timeout)
    if out.exists():
        return None, f"there is already a file called {out.name} there"
    timeout = max(1.0, float(timeout))
    import time
    end = time.time() + timeout
    part = _scratch(out)
    _remove_ours(part)
    detail = ""
    try:
        if not os.environ.get("ASSISTANT_NO_AVFOUNDATION"):
            ok, why = _speech_reader(video, part, rate, timeout)
            if ok:
                if not _place(str(part), str(out)):
                    return None, f"there is already a file called {out.name} there"
                return out, "avfoundation"
            if why == _NO_SOUND:
                return None, why
            if why == "it took too long":
                return None, "getting the talking out of that video took too long"
            detail = why or ""
            _remove_ours(part)
        if _afconvert_ok():
            try:
                r = subprocess.run(["afconvert", "-f", "WAVE", "-d", f"LEI16@{int(rate)}", "-c", "1", video, str(part)],
                                   stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace",
                                   timeout=max(1.0, end - time.time()))
            except subprocess.TimeoutExpired:
                return None, "getting the talking out of that video took too long"
            if r.returncode == 0 and part.is_file() and part.stat().st_size > 44 and (_wav_duration(str(part)) or 0) > 0:
                done = part if _place(str(part), str(out)) else None
                return (out, "afconvert") if done else (None, f"there is already a file called {out.name} there")
            detail = detail or _last_line(r.stderr)
        return None, "I couldn't read any sound in that video. " + detail
    except OSError as e:
        return None, f"I couldn't get the talking out of that video ({e})"
    finally:
        _remove_ours(part)


class _WindowsSoundError(Exception):
    pass


_MF_GUIDS = {
    "MF_MT_MAJOR_TYPE": "48eba18e-f8c9-4687-bf11-0a74c9f96a8f",
    "MF_MT_SUBTYPE": "f7e34c9a-42e8-4714-b74b-cb29d72c35e5",
    "MF_MT_AUDIO_NUM_CHANNELS": "37e48bf5-645e-4c5b-89de-ada9e29b696a",
    "MF_MT_AUDIO_SAMPLES_PER_SECOND": "5faeeae7-0290-4c31-9e8a-c534f68d9dba",
    "MF_MT_AUDIO_BITS_PER_SAMPLE": "f2deb57f-40fa-4764-aa33-ed4f2d1ff669",
    "MFMediaType_Audio": "73647561-0000-0010-8000-00aa00389b71",
    "MFAudioFormat_PCM": "00000001-0000-0010-8000-00aa00389b71",
    "MFAudioFormat_Float": "00000003-0000-0010-8000-00aa00389b71",
}
_NO_SOUND = "there's no sound in it"
_MF_WORDS = {
    0xC00D36C4: "Windows doesn't know that kind of file",
    0xC00D36B4: "Windows can't turn that sound into plain samples",
    0xC00D5212: "Windows has no decoder for that kind of sound",
    0xC00D36B9: _NO_SOUND,
    0xC00D36B3: _NO_SOUND,
    0x80070002: "the file isn't there",
    0x80070005: "Windows wasn't allowed to open it",
}


_MP3_DECODER_DELAY = 529
_LAME_DELAY = 576


def _itunes_note(b):
    for k, s, e in _boxes(b, 0, len(b)):
        if k != b"udta":
            continue
        meta = _child(b, s, e, b"meta")
        ilst = _child(b, meta[0] + 4, meta[1], b"ilst") if meta else None
        for k2, s2, e2 in _boxes(b, *ilst) if ilst else []:
            if k2 != b"----":
                continue
            name = _child(b, s2, e2, b"name")
            data = _child(b, s2, e2, b"data")
            if name and data and b[name[0] + 4:name[1]] == b"iTunSMPB":
                words = b[data[0] + 8:data[1]].decode("latin-1").split()
                try:
                    return int(words[1], 16), int(words[2], 16), int(words[3], 16)
                except (IndexError, ValueError):
                    return None
    return None


def _stts_totals(b, stbl):
    stts = _child(b, stbl[0], stbl[1], b"stts")
    if not stts:
        return None
    n = struct.unpack_from(">I", b, stts[0] + 4)[0]
    packets = total = 0
    for i in range(min(n, (stts[1] - stts[0] - 8) // 8)):
        count, delta = struct.unpack_from(">II", b, stts[0] + 8 + 8 * i)
        packets += count
        total += count * delta
    return packets, total


def _mp4_warmup(path):
    with open(path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        moov = next(((s, e) for k, s, e in _file_boxes(f, 0, size) if k == b"moov"), None)
        if not moov or moov[1] - moov[0] > 64 * 1024 * 1024:
            return None
        f.seek(moov[0])
        b = f.read(moov[1] - moov[0])
    if any(k == b"mvex" for k, _, _ in _boxes(b, 0, len(b))):
        return None
    for k, s, e in _boxes(b, 0, len(b)):
        if k != b"trak":
            continue
        mdia = _child(b, s, e, b"mdia")
        hdlr = _child(b, mdia[0], mdia[1], b"hdlr") if mdia else None
        if not hdlr or b[hdlr[0] + 8:hdlr[0] + 12] != b"soun":
            continue
        mdhd = _child(b, mdia[0], mdia[1], b"mdhd")
        minf = _child(b, mdia[0], mdia[1], b"minf")
        stbl = _child(b, minf[0], minf[1], b"stbl") if minf else None
        stsd = _child(b, stbl[0], stbl[1], b"stsd") if stbl else None
        if not mdhd or not stsd or b[stsd[0] + 12:stsd[0] + 16] != b"mp4a":
            return None
        scale = _scale_and_length(b, mdhd[0])[0]
        counted = _stts_totals(b, stbl)
        if not scale or not counted or not counted[0]:
            return None
        frame = 1024 / scale
        packets, total = counted
        kept = [packets * 1024 / scale, total / scale]
        note = _itunes_note(b)
        if note and note[0]:
            delay, _, played = note
            return delay / scale, kept + [(delay + played) / scale], frame, False
        mvhd = _child(b, 0, len(b), b"mvhd")
        movie_scale = _scale_and_length(b, mvhd[0])[0] if mvhd else None
        edts = _child(b, s, e, b"edts")
        elst = _child(b, edts[0], edts[1], b"elst") if edts else None
        used = [(seg, m) for seg, m in (_edits(b, elst[0], elst[1]) if elst else []) if m >= 0]
        if len(used) == 1 and used[0][1] > 0:
            front = used[0][1] / scale
            if movie_scale:
                kept.append(front + used[0][0] / movie_scale)
            return front, kept, frame, False
        return None
    return None


def _mp3_frames(path, p, size):
    if size > 64 * 1024 * 1024:
        return None
    with open(path, "rb") as f:
        b = f.read(size)
    first = _mpa_frame(b, p)
    if not first:
        return None
    q, n = p, 0
    while True:
        fh = _mpa_frame(b, q)
        if not fh:
            break
        if fh[1] != first[1] or fh[2] != first[2]:
            return None
        q += fh[0]
        n += 1
    return (n, first[1]) if n else None


def _mp3_warmup(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        b = f.read(min(size, 1024 * 1024))
    start = _id3_end(b[:10])
    if start > len(b) - 4096 and len(b) < size:
        with open(path, "rb") as f:
            b = f.read(min(size, start + 1024 * 1024))
    p, h = _first_frame(b, start)
    if p is None:
        return None
    flen, spf, rate, bitrate, mpeg1, mono = h
    if not rate or (b[p + 1] >> 1) & 3 != 1:
        return None
    x = p + 4 + ((17 if mono else 32) if mpeg1 else (9 if mono else 17))
    if b[x:x + 4] in (b"Xing", b"Info"):
        flags = struct.unpack_from(">I", b, x + 4)[0]
        if not flags & 1:
            return None
        frames = struct.unpack_from(">I", b, x + 8)[0]
        if not frames:
            return None
        q = x + 8 + 4 + (4 if flags & 2 else 0) + (100 if flags & 4 else 0) + (4 if flags & 8 else 0)
        if b[q:q + 4] in (b"LAME", b"Lavf", b"Lavc") and q + 24 <= len(b):
            delay = int.from_bytes(b[q + 21:q + 24], "big") >> 12
            if delay > 1152:
                return None
        else:
            delay = _LAME_DELAY
        return (delay + _MP3_DECODER_DELAY) / rate, [frames * spf / rate], spf / rate, True
    if b[p + 36:p + 40] == b"VBRI":
        return None
    counted = _mp3_frames(path, p, size)
    if not counted:
        return None
    frames, spf = counted
    return (_LAME_DELAY + _MP3_DECODER_DELAY) / rate, [frames * spf / rate], spf / rate, False


def _drop_warmup(raw, layout, channels, rate, path, first_time):
    width = (1 if layout == "u8" else {"s16": 2, "s24": 3, "s32": 4, "f32": 4, "f64": 8}[layout[:3]]) * channels
    frames = len(raw) // width
    drop = 0
    if first_time is not None and first_time < 0:
        drop = int(round(-first_time * rate / 10_000_000))
    else:
        kind = real_kind(path)
        try:
            w = _mp4_warmup(path) if kind == ".m4a" else _mp3_warmup(path) if kind == ".mp3" else None
        except Exception:
            w = None
        if w:
            front, lengths, frame, may_play_first = w
            near = 8
            base = [(round(x * rate), round(front * rate)) for x in lengths]
            kept = list(base)
            gone = [n - f for n, f in base]
            whole = list(base)
            if may_play_first:
                one = round(frame * rate)
                whole += [(n + one, f + one) for n, f in base]
                kept += [(n + one, f + one) for n, f in base]
                kept += [(n + one - f, one) for n, f in base]
            if kind == ".mp3":
                kept += [(n - _MP3_DECODER_DELAY, f - _MP3_DECODER_DELAY) for n, f in whole]
            for n, f in kept:
                if abs(frames - n) <= near and all(abs(frames - g) > near for g in gone):
                    drop = f
                    break
    if 0 < drop < frames:
        return raw[drop * width:]
    return raw


def _mf_read_pcm(path, longest, on_chunk=None):
    import ctypes
    import uuid
    from ctypes import POINTER, byref, c_int, c_long, c_longlong, c_uint32, c_ulong, c_void_p, c_wchar_p

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_uint16), ("Data3", ctypes.c_uint16),
                    ("Data4", ctypes.c_ubyte * 8)]

    G = {k: GUID.from_buffer_copy(uuid.UUID(v).bytes_le) for k, v in _MF_GUIDS.items()}

    def com(obj, index, *argtypes, restype=c_long):
        table = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
        return ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)(table[index])

    def release(obj):
        if obj and obj.value:
            com(obj, 2, restype=c_ulong)(obj)
            obj.value = None

    def check(hr, what):
        if hr < 0:
            code = hr & 0xFFFFFFFF
            raise _WindowsSoundError(_MF_WORDS.get(code, f"Windows said 0x{code:08X} at {what}"))

    try:
        ole32 = ctypes.WinDLL("ole32")
        mfplat = ctypes.WinDLL("mfplat")
        mfrw = ctypes.WinDLL("mfreadwrite")
    except OSError:
        raise _WindowsSoundError("this PC is missing Windows' own media parts (some editions of Windows leave "
                                 "them out; Microsoft's free Media Feature Pack adds them back)")
    ole32.CoInitializeEx.argtypes, ole32.CoInitializeEx.restype = [c_void_p, c_uint32], c_long
    ole32.CoUninitialize.argtypes, ole32.CoUninitialize.restype = [], None
    mfplat.MFStartup.argtypes, mfplat.MFStartup.restype = [c_ulong, c_uint32], c_long
    mfplat.MFShutdown.argtypes, mfplat.MFShutdown.restype = [], c_long
    mfplat.MFCreateMediaType.argtypes, mfplat.MFCreateMediaType.restype = [POINTER(c_void_p)], c_long
    mfrw.MFCreateSourceReaderFromURL.argtypes = [c_wchar_p, c_void_p, POINTER(c_void_p)]
    mfrw.MFCreateSourceReaderFromURL.restype = c_long

    FIRST_AUDIO, ALL_STREAMS = 0xFFFFFFFD, 0xFFFFFFFE
    END_OF_STREAM, READ_ERROR, TYPE_CHANGED = 0x2, 0x1, 0x20
    hr = ole32.CoInitializeEx(None, 0x0)
    com_started = hr >= 0
    mf_started = False
    reader, partial, current = c_void_p(), c_void_p(), c_void_p()
    chunks, total = [], 0
    try:
        check(mfplat.MFStartup(0x00020070, 0x1), "start")
        mf_started = True
        check(mfrw.MFCreateSourceReaderFromURL(os.path.abspath(path), None, byref(reader)), "open")
        select = com(reader, 4, c_uint32, c_int)
        select(reader, ALL_STREAMS, 0)
        check(select(reader, FIRST_AUDIO, 1), "choosing the sound")
        check(mfplat.MFCreateMediaType(byref(partial)), "media type")
        set_guid = com(partial, 24, POINTER(GUID), POINTER(GUID))
        check(set_guid(partial, byref(G["MF_MT_MAJOR_TYPE"]), byref(G["MFMediaType_Audio"])), "sound type")
        check(set_guid(partial, byref(G["MF_MT_SUBTYPE"]), byref(G["MFAudioFormat_PCM"])), "plain samples")
        check(com(partial, 21, POINTER(GUID), c_uint32)(partial, byref(G["MF_MT_AUDIO_BITS_PER_SAMPLE"]), 16), "16-bit")
        set_type = com(reader, 7, c_uint32, c_void_p, c_void_p)
        if set_type(reader, FIRST_AUDIO, None, partial) < 0:
            com(partial, 19, POINTER(GUID))(partial, byref(G["MF_MT_AUDIO_BITS_PER_SAMPLE"]))
            check(set_type(reader, FIRST_AUDIO, None, partial), "plain samples")
        check(com(reader, 6, c_uint32, POINTER(c_void_p))(reader, FIRST_AUDIO, byref(current)), "reading the type")
        get_u32 = com(current, 7, POINTER(GUID), POINTER(c_uint32))

        def u32(name):
            v = c_uint32(0)
            check(get_u32(current, byref(G[name]), byref(v)), name)
            return v.value
        channels, rate, bits = (u32("MF_MT_AUDIO_NUM_CHANNELS"), u32("MF_MT_AUDIO_SAMPLES_PER_SECOND"),
                                u32("MF_MT_AUDIO_BITS_PER_SAMPLE"))
        sub = GUID()
        check(com(current, 10, POINTER(GUID), POINTER(GUID))(current, byref(G["MF_MT_SUBTYPE"]), byref(sub)), "subtype")
        floats = bytes(sub) == bytes(G["MFAudioFormat_Float"])
        layout = {(False, 16): "s16le", (False, 24): "s24le", (False, 32): "s32le", (False, 8): "u8",
                  (True, 32): "f32le", (True, 64): "f64le"}.get((floats, bits))
        if not layout or not channels or not rate:
            raise _WindowsSoundError(f"Windows gave the sound in a form I can't read ({bits}-bit)")
        cap = int(longest * rate * channels * max(1, bits // 8))
        read = com(reader, 9, c_uint32, c_uint32, POINTER(c_uint32), POINTER(c_uint32), POINTER(c_longlong),
                   POINTER(c_void_p))
        empty = 0
        first_time = None
        while total < cap:
            flags, sample, stamp = c_uint32(0), c_void_p(), c_longlong(0)
            check(read(reader, FIRST_AUDIO, 0, None, byref(flags), byref(stamp), byref(sample)), "reading")
            try:
                if flags.value & TYPE_CHANGED:
                    raise _WindowsSoundError("the sound changed form part way through")
                empty = 0 if sample.value else empty + 1
                if empty > 10000:
                    raise _WindowsSoundError("Windows kept giving no sound")
                if sample.value and first_time is None:
                    first_time = stamp.value
                if sample.value:
                    buf = c_void_p()
                    check(com(sample, 41, POINTER(c_void_p))(sample, byref(buf)), "the sound's buffer")
                    try:
                        ptr, most, now = c_void_p(), c_uint32(0), c_uint32(0)
                        check(com(buf, 3, POINTER(c_void_p), POINTER(c_uint32), POINTER(c_uint32))(
                            buf, byref(ptr), byref(most), byref(now)), "locking the buffer")
                        try:
                            if now.value and ptr.value:
                                piece = ctypes.string_at(ptr.value, now.value)
                                if on_chunk is None:
                                    chunks.append(piece)
                                else:
                                    on_chunk(piece, layout, channels, rate)
                                total += now.value
                        finally:
                            com(buf, 4)(buf)
                    finally:
                        release(buf)
            finally:
                release(sample)
            if flags.value & READ_ERROR:
                raise _WindowsSoundError("Windows stopped part way through the sound")
            if flags.value & END_OF_STREAM:
                break
    finally:
        release(current)
        release(partial)
        release(reader)
        if mf_started:
            mfplat.MFShutdown()
        if com_started:
            ole32.CoUninitialize()
    if not total:
        raise _WindowsSoundError(_NO_SOUND)
    if on_chunk is not None:
        return None, layout, channels, rate
    raw = b"".join(chunks)
    if total < cap:
        raw = _drop_warmup(raw, layout, channels, rate, path, first_time)
    return raw[:cap], layout, channels, rate


_PC_WAYS = ("The same song saved as a .wav file would work, or one free add-on reads every kind: tell the Assistant "
            "\"set up my PC\"")


def _named_right(path, kind, work):
    if not _wants_alias(path, kind):
        return path
    dst = os.path.join(work, "song" + kind)
    shutil.copyfile(path, dst)
    return dst


class _Squash:

    def __init__(self, want):
        self.want = want
        self.out = array.array("h")
        self._left = array.array("h")
        self._at = 0.0

    def add(self, raw, layout, channels, rate):
        a = _to_mono16(raw, layout, channels)
        if rate == self.want:
            self.out.extend(a)
            return
        buf = self._left + a
        step = rate / self.want
        i, n = self._at, len(buf)
        while i + step <= n:
            lo, hi = int(i), int(i + step)
            seg = buf[lo:hi] or buf[lo:lo + 1]
            self.out.append(sum(seg) // len(seg))
            i += step
        cut = int(i)
        self._left = buf[cut:]
        self._at = i - cut


def _is_video(path):
    return str(path).lower().endswith(VIDEO_ENDINGS) and real_kind(path) == ".m4a"


def _decode_windows(path, rate, video=False):
    if video and _is_video(path):
        try:
            sq = _Squash(rate)
            _mf_read_pcm(path, LONGEST_VIDEO, on_chunk=sq.add)
            return sq.out, "windows"
        except _WindowsSoundError as e:
            return None, f"this PC couldn't read the sound of that video ({e})"
        except Exception as e:
            return None, f"this PC couldn't read the sound of that video ({type(e).__name__}: {e})"
    work = tempfile.mkdtemp()
    try:
        src = _named_right(path, real_kind(path), work)
        raw, layout, ch, src_rate = _mf_read_pcm(src, LONGEST_SONG)
        return _resample(_to_mono16(raw, layout, ch), src_rate, rate), "windows"
    except _WindowsSoundError as e:
        return None, f"this PC couldn't read that song ({e}). {_PC_WAYS}"
    except Exception as e:
        return None, f"this PC couldn't read that song ({type(e).__name__}: {e}). {_PC_WAYS}"
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _extract_windows(video, wav):
    try:
        raw, layout, ch, rate = _mf_read_pcm(video, LONGEST_VIDEO)
        if layout != "s16le":
            a = _to_16(raw, layout, ch)
            if sys.byteorder == "big":
                a.byteswap()
            raw = a.tobytes()
    except _WindowsSoundError as e:
        return None, str(e), False
    except Exception as e:
        return None, f"{type(e).__name__}: {e}", False
    if len(raw) < 2000:
        return None, _NO_SOUND, False
    for _ in range(100):
        cand = _free(wav)
        try:
            fh = open(cand, "xb")
        except FileExistsError:
            continue
        except OSError as e:
            return None, str(e), True
        try:
            with fh, wave.open(fh, "wb") as w:
                w.setnchannels(ch)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes(raw)
            return cand, "", False
        except (OSError, wave.Error) as e:
            _remove_ours(cand)
            return None, str(e), True
    return None, f"there are too many files called {Path(wav).stem} there already", True


def main():
    args = sys.argv[1:]
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if not args:
        print(__doc__)
        return 2
    if args[0] == "--lead-in" and len(args) >= 2:
        for a in args[1:]:
            print(f"{Path(a).name}: the music starts {lead_in(a):.2f} s in")
        return 0
    if args[0] == "--extract" and len(args) == 3:
        got, how = extract_audio(args[1], args[2])
        print(f"Made {got} ({how})" if got else how)
        return 0 if got else 1
    for a in args:
        d = duration(a)
        print(f"{Path(a).name}: {real_kind(a) or 'unknown kind'}, " + (f"{d:.3f} s" if d else "length unknown"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
