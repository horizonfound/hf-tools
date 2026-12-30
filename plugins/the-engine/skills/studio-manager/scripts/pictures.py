#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import io
import mmap
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import warnings
from pathlib import Path

import addons
import exif_read
import this_computer

RAW = {".cr2", ".cr3", ".nef", ".nrw", ".arw", ".srf", ".sr2", ".dng", ".raf", ".orf", ".rw2", ".pef", ".srw", ".3fr", ".erf", ".iiq"}
RAW |= set(this_computer.MORE_RAW)
HEIC = {".heic", ".heif", ".hif"}
_limits_set = False
_heif_ok = False
_heif_when = 0.0
_sips_here = None


def use_sips():
    global _sips_here
    if _sips_here is None:
        _sips_here = bool(shutil.which("sips"))
    return _sips_here and not os.environ.get("ASSISTANT_NO_SIPS")


def _pillow():
    global _limits_set, _heif_ok, _heif_when
    try:
        from PIL import Image
    except Exception:
        return None
    if not _limits_set:
        _limits_set = True
        Image.MAX_IMAGE_PIXELS = max(Image.MAX_IMAGE_PIXELS or 0, 250_000_000)
        warnings.filterwarnings("ignore", category=Image.DecompressionBombWarning)
    if not _heif_ok and time.time() - _heif_when > 5:
        _heif_when = time.time()
        try:
            if addons.needed():
                addons.look_again()
            import pillow_heif
            pillow_heif.register_heif_opener()
            pillow_heif.libheif_version()
            _heif_ok = True
        except Exception:
            for m in [m for m in sys.modules if m.split(".")[0] == "pillow_heif"]:
                del sys.modules[m]
    return Image


def ready():
    if use_sips():
        return True, "the Mac's own picture tool"
    if _pillow():
        return True, "Pillow"
    if this_computer.MAC and not os.environ.get("ASSISTANT_NO_SIPS"):
        return False, ("This Mac's own picture tool (sips, which every Mac comes with) can't be found, so I can't "
                       "make previews of your photos. One free add-on can do the same job: Pillow (one command adds "
                       "it: python3 -m pip install pillow).")
    return False, (f"This {this_computer.COMPUTER} needs one free add-on before I can make previews of your photos. "
                   "It is called Pillow (tell the Assistant: set up my PC).")


def heic_ok():
    if use_sips():
        return True
    return bool(_pillow()) and _heif_ok


def why_not(src):
    if use_sips():
        return None
    ok, words = ready()
    if not ok:
        return words
    ext = Path(src).suffix.lower()
    if ext in HEIC and not heic_ok():
        if addons.noted("pillow-heif"):
            return "The add-on that opens iPhone photos (HEIC) won't run on this PC. A JPEG copy of the photo works. Nothing was changed."
        return (f"iPhone photos (HEIC) need one free add-on on this {this_computer.COMPUTER} (pillow-heif). Tell the "
                "Assistant: set up my PC. Nothing was changed.")
    if ext in RAW and ext not in HEIC:
        gen = _raw_jpegs(src)
        try:
            found = next(gen, None) is not None
        finally:
            gen.close()
        if not found:
            return "I could not find the preview the camera keeps inside this RAW file, so I can't show it here. Nothing was changed."
        return "The preview inside this RAW file could not be opened here. Nothing was changed."
    return "This photo could not be opened here. Nothing was changed."


def _jpeg_head(b, off, limit=None, strict=False):
    n = len(b) if limit is None else min(len(b), limit)
    if off < 0 or off + 4 > n or b[off] != 0xFF or b[off + 1] != 0xD8:
        return None
    p, sof, dqt = off + 2, None, False
    for _ in range(400):
        if p + 4 > n or b[p] != 0xFF:
            return None
        m = b[p + 1]
        if m == 0xFF:
            p += 1
            continue
        if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
            p += 2
            continue
        if m == 0xD9:
            return None
        seg = struct.unpack_from(">H", b, p + 2)[0]
        if seg < 2:
            return None
        if m == 0xDB:
            dqt = True
        if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC) and sof is None:
            if p + 10 > n:
                return None
            bits, comps = b[p + 4], b[p + 9]
            h, w = struct.unpack_from(">HH", b, p + 5)
            if not w or not h:
                return None
            if strict and (bits != 8 or comps not in (1, 3) or w > 30000 or h > 30000 or min(w, h) < 64):
                return None
            sof = (m, w, h)
        if m == 0xDA:
            if not sof or (strict and not dqt):
                return None
            return sof + (p,)
        p += 2 + seg
    return None


def _jpeg_kind(b, off, limit=None):
    head = _jpeg_head(b, off, limit)
    return head[:3] if head else None


def _jpeg_end(b, sos):
    try:
        q = sos + 2 + struct.unpack_from(">H", b, sos + 2)[0]
    except struct.error:
        return None
    e = b.find(b"\xff\xd9", q)
    return e + 2 if e >= 0 else None


def _tiff_candidates(b):
    if b[:2] == b"II":
        e = "<"
    elif b[:2] == b"MM":
        e = ">"
    else:
        return []
    size = len(b)
    out, seen = [], set()
    sizes = {1: 1, 2: 1, 3: 2, 4: 4, 6: 1, 7: 1, 8: 2, 9: 4, 13: 4}

    def values(typ, cnt, p):
        width = sizes.get(typ)
        if not width or cnt < 1 or cnt > 64:
            return None
        vo = p + 8 if width * cnt <= 4 else struct.unpack_from(e + "I", b, p + 8)[0]
        if vo + width * cnt > size:
            return None
        fmt = {1: "B", 3: "H", 4: "I", 13: "I"}.get(typ)
        return list(struct.unpack_from(e + fmt * cnt, b, vo)) if fmt else None

    def walk(off, depth):
        hops = 0
        while off and off not in seen and off + 2 <= size and depth < 4 and hops < 12:
            seen.add(off)
            hops += 1
            n = struct.unpack_from(e + "H", b, off)[0]
            if n > 400 or off + 2 + n * 12 + 4 > size:
                return
            t = {}
            for k in range(n):
                p = off + 2 + k * 12
                tag, typ, cnt = struct.unpack_from(e + "HHI", b, p)
                if tag == 0x002E and typ == 7 and cnt > 4:
                    out.append((struct.unpack_from(e + "I", b, p + 8)[0], cnt))
                elif tag in (0x0111, 0x0117, 0x0201, 0x0202, 0x014A):
                    t[tag] = values(typ, cnt, p)
            if t.get(0x0201) and t.get(0x0202):
                out.append((t[0x0201][0], t[0x0202][0]))
            if t.get(0x0111) and t.get(0x0117) and len(t[0x0111]) == 1:
                out.append((t[0x0111][0], t[0x0117][0]))
            for sub in t.get(0x014A) or []:
                walk(sub, depth + 1)
            off = struct.unpack_from(e + "I", b, off + 2 + n * 12)[0]

    try:
        walk(struct.unpack_from(e + "I", b, 4)[0], 0)
    except (struct.error, IndexError, ValueError):
        pass
    return out


def _cr3_candidates(b):
    out = []
    head = min(len(b), 4 * 1024 * 1024)
    for name in (b"PRVW", b"THMB"):
        i = b.find(name, 0, head)
        if i >= 4:
            end = i - 4 + struct.unpack_from(">I", b, i - 4)[0]
            j = b.find(b"\xff\xd8\xff", i, min(end, len(b)))
            if j > 0:
                out.append((j, end - j))
    try:
        for kind, s, e in exif_read._iter_boxes(b, 0, len(b)):
            if kind != b"moov":
                continue
            for k2, s2, e2 in exif_read._iter_boxes(b, s, e):
                if k2 != b"trak":
                    continue
                stsz = b.find(b"stsz", s2, e2)
                co64 = b.find(b"co64", s2, e2)
                stco = b.find(b"stco", s2, e2)
                if stsz > 0 and (co64 > 0 or stco > 0):
                    fixed, count = struct.unpack_from(">II", b, stsz + 8)
                    length = fixed or (struct.unpack_from(">I", b, stsz + 16)[0] if count else 0)
                    offset = struct.unpack_from(">Q", b, co64 + 12)[0] if co64 > 0 else struct.unpack_from(">I", b, stco + 12)[0]
                    if length and offset:
                        out.append((offset, length))
                break
    except (struct.error, ValueError, IndexError):
        pass
    return out


def _raf_candidates(b):
    try:
        return [struct.unpack_from(">II", b, 84)]
    except struct.error:
        return []


def _scan_candidates(b, most=8):
    out, p = [], 0
    while len(out) < most:
        p = b.find(b"\xff\xd8\xff", p)
        if p < 0:
            break
        head = _jpeg_head(b, p, strict=True)
        if head and head[0] in (0xC0, 0xC1, 0xC2):
            end = _jpeg_end(b, head[3])
            if end:
                out.append((p, end - p))
                p = end
                continue
        p += 3
    return out


def _checked(b, cands, strict=False):
    good, seen = [], set()
    for off, length in cands:
        if off in seen or off <= 0 or off >= len(b) or length <= 1024:
            continue
        seen.add(off)
        end = min(len(b), off + length)
        head = _jpeg_head(b, off, end, strict=strict)
        if head and head[0] in (0xC0, 0xC1, 0xC2):
            good.append((max(head[1], head[2]), off, end - off))
    return good


def _raw_candidates(b, ext, want):
    if b[4:8] == b"ftyp":
        cands = _cr3_candidates(b)
    elif b[:8] == b"FUJIFILM":
        cands = _raf_candidates(b)
    elif b[:2] in (b"II", b"MM"):
        cands = _tiff_candidates(b)
    else:
        cands = []
    good = _checked(b, cands)
    if ext in RAW and (not good or max(g[0] for g in good) < min(want or 640, 1000)):
        known = {g[1] for g in good}
        good += [g for g in _checked(b, _scan_candidates(b), strict=True) if g[1] not in known]
    return good


def _ordered(good, want):
    big = sorted(g for g in good if want and g[0] >= want)
    rest = sorted((g for g in good if not (want and g[0] >= want)), reverse=True)
    return big + rest


def _raw_spots(path, want=0):
    try:
        with open(path, "rb") as fh:
            if os.fstat(fh.fileno()).st_size < 64:
                return []
            with mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as b:
                return _ordered(_raw_candidates(b, Path(path).suffix.lower(), want), want)
    except Exception:
        return []


def _raw_jpegs(path, want=0):
    for edge, off, length in _raw_spots(path, want):
        try:
            with open(path, "rb") as fh:
                fh.seek(off)
                data = fh.read(length)
        except OSError:
            return
        if len(data) == length:
            yield data


def embedded_jpeg(path, want=0):
    gen = _raw_jpegs(path, want)
    try:
        return next(gen, None)
    finally:
        gen.close()


def _s15(x):
    return struct.pack(">i", int(round(x * 65536)))


def _adobe_rgb_icc():
    def xyz(x, y, z):
        return b"XYZ " + b"\0" * 4 + _s15(x) + _s15(y) + _s15(z)

    def curve(gamma):
        return b"curv" + b"\0" * 4 + struct.pack(">IH", 1, int(round(gamma * 256))) + b"\0\0"

    name = b"Adobe RGB (1998) compatible\0"
    tags = [(b"desc", b"desc" + b"\0" * 4 + struct.pack(">I", len(name)) + name + struct.pack(">IIHB", 0, 0, 0, 0) + b"\0" * 67),
            (b"cprt", b"text" + b"\0" * 4 + b"No copyright, use freely\0"),
            (b"wtpt", xyz(0.95045, 1.0, 1.08905)),
            (b"rXYZ", xyz(0.60974, 0.31111, 0.01947)), (b"gXYZ", xyz(0.20528, 0.62567, 0.06087)), (b"bXYZ", xyz(0.14919, 0.06322, 0.74457)),
            (b"rTRC", curve(563 / 256)), (b"gTRC", curve(563 / 256)), (b"bTRC", curve(563 / 256))]
    table, body, start = struct.pack(">I", len(tags)), b"", 128 + 4 + 12 * len(tags)
    for sig, data in tags:
        data += b"\0" * (-len(data) % 4)
        table += sig + struct.pack(">II", start + len(body), len(data))
        body += data
    head = (struct.pack(">I", 128 + len(table) + len(body)) + b"\0" * 4 + struct.pack(">I", 0x02100000) + b"mntrRGB XYZ "
            + struct.pack(">6H", 2000, 1, 1, 0, 0, 0) + b"acsp" + b"\0" * 24 + struct.pack(">I", 0)
            + _s15(0.9642) + _s15(1.0) + _s15(0.8249) + b"\0" * 48)
    return head + table + body


_cms = {}


def _srgb_transform():
    if "t" not in _cms:
        try:
            from PIL import ImageCms
            _cms["t"] = ImageCms.buildTransform(ImageCms.ImageCmsProfile(io.BytesIO(_adobe_rgb_icc())),
                                                ImageCms.createProfile("sRGB"), "RGB", "RGB")
        except Exception:
            _cms["t"] = None
    return _cms["t"]


def _adobe_says(color_space, interop):
    return color_space == 2 or (color_space == 0xFFFF and interop in (None, "R03"))


def _entry(t, ifd_off, tag):
    off = ifd_off + t.base
    n = t.u16(off)
    for k in range(min(n, 400)):
        p = off + 2 + 12 * k
        if t.u16(p) == tag:
            return t.u32(p + 8)
    return None


def _raw_adobe(path):
    want = {0x8769, 0xA001, 0xA005, 0x00B4}
    try:
        with open(path, "rb") as fh:
            if os.fstat(fh.fileno()).st_size < 64:
                return False
            with mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as b:
                out, canon, inter = {}, {}, None
                if b[4:8] == b"ftyp":
                    for kind, s, e in exif_read._iter_boxes(b, 0, len(b)):
                        if kind != b"moov":
                            continue
                        for k2, s2, e2 in exif_read._iter_boxes(b, s, e):
                            if k2 == b"uuid":
                                for k3, s3, e3 in exif_read._iter_boxes(b, s2 + 16, e2):
                                    if k3 in (b"CMT2", b"CMT3"):
                                        t = exif_read._Tiff(b, s3)
                                        t.ifd(t.first_ifd, want, out if k3 == b"CMT2" else canon)
                        break
                elif b[:2] in (b"II", b"MM"):
                    t = exif_read._Tiff(b, 0)
                    t.ifd(t.first_ifd, {0x8769}, out)
                    if isinstance(out.get(0x8769), int):
                        t.ifd(out[0x8769], want, out)
                        if isinstance(out.get(0xA005), int):
                            got = {}
                            t.ifd(out[0xA005], {0x0001}, got)
                            inter = got.get(0x0001)
                        if b[8:10] == b"CR":
                            mn = _entry(t, out[0x8769], 0x927C)
                            if mn:
                                t.ifd(mn, {0x00B4}, canon)
                else:
                    return False
                if canon.get(0x00B4) in (1, 2):
                    return canon[0x00B4] == 2
                return _adobe_says(out.get(0xA001), inter)
    except Exception:
        return False


def _adobe_in(im):
    try:
        ex = im.getexif()
        cs = ex.get_ifd(0x8769).get(0xA001)
        if cs is None:
            return None
        return _adobe_says(cs, ex.get_ifd(0xA005).get(0x0001))
    except Exception:
        return None


def _in_srgb(im):
    try:
        from PIL import ImageCms
    except Exception:
        return im
    icc = im.info.get("icc_profile")
    try:
        if icc:
            out = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile("sRGB"), outputMode="RGB")
            return out if out is not None else im
    except Exception:
        pass
    return im


_TURN = {2: "FLIP_LEFT_RIGHT", 3: "ROTATE_180", 4: "FLIP_TOP_BOTTOM", 5: "TRANSPOSE", 6: "ROTATE_270", 7: "TRANSVERSE", 8: "ROTATE_90"}


def _const(Image, group, name):
    return getattr(getattr(Image, group, Image), name)


def _decode(Image, ImageOps, fp, want, raw=None, raw_adobe=None):
    try:
        im = Image.open(fp)
        icc = im.info.get("icc_profile") if im.mode in ("RGB", "RGBA") else None
        adobe = False
        if not icc and im.mode == "RGB":
            said = _adobe_in(im)
            adobe = said if said is not None else bool(raw_adobe)
        if want and im.format == "JPEG":
            im.draft("RGB", (want, want))
        turn = im.getexif().get(0x0112)
        im = ImageOps.exif_transpose(im)
        if raw is not None and (not turn or turn == 1):
            o = exif_read.read(raw).get("orientation")
            if o in _TURN:
                im = im.transpose(_const(Image, "Transpose", _TURN[o]))
        if im.mode != "RGB":
            if im.mode in ("RGBA", "LA", "P", "PA"):
                im = im.convert("RGBA")
                flat = Image.new("RGB", im.size, (255, 255, 255))
                flat.paste(im, mask=im.split()[-1])
                im = flat
            else:
                im = im.convert("RGB")
        im.load()
        im.info.pop("icc_profile", None)
        if adobe:
            t = _srgb_transform()
            if t is not None:
                from PIL import ImageCms
                im = ImageCms.applyTransform(im, t)
                im.info.pop("icc_profile", None)
            else:
                im.info["icc_profile"] = _adobe_rgb_icc()
        elif icc:
            im.info["icc_profile"] = icc
        return im
    except Exception:
        return None


def _open(src, want=0):
    Image = _pillow()
    if Image is None:
        return None
    try:
        from PIL import ImageOps
    except Exception:
        return None
    src = Path(src)
    if src.suffix.lower() not in RAW or src.suffix.lower() in HEIC:
        return _decode(Image, ImageOps, src, want)
    adobe = None
    gen = _raw_jpegs(src, want)
    try:
        for data in gen:
            if adobe is None:
                adobe = _raw_adobe(src)
            im = _decode(Image, ImageOps, io.BytesIO(data), want, raw=src, raw_adobe=adobe)
            if im is not None:
                return im
    finally:
        gen.close()
    return None


def make_jpeg(src, dst, size, quality=82):
    src, dst = Path(src), Path(dst)
    if use_sips():
        try:
            r = subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", str(quality), "-Z", str(size), str(src), "--out", str(dst)],
                               capture_output=True, encoding="utf-8", errors="replace")
            return r.returncode == 0 and dst.exists()
        except OSError:
            return False
    im = _open(src, size)
    if im is None:
        return False
    tmp = dst.with_name(dst.name + ".part")
    try:
        if max(im.size) > size:
            im.thumbnail((size, size))
        kw = {"quality": int(quality)}
        if im.info.get("icc_profile"):
            kw["icc_profile"] = im.info["icc_profile"]
        im.save(tmp, "JPEG", **kw)
        this_computer.replace(tmp, dst)
        return dst.exists()
    except Exception:
        try:
            tmp.unlink()
        except OSError:
            pass
        return False


def bmp_pixels(path):
    d = Path(path).read_bytes()
    if d[:2] != b"BM":
        raise ValueError("not a BMP")
    if len(d) < 54:
        raise ValueError("BMP cut short")
    off = struct.unpack_from("<I", d, 10)[0]
    w, h = struct.unpack_from("<ii", d, 18)
    bpp = struct.unpack_from("<H", d, 28)[0]
    comp = struct.unpack_from("<I", d, 30)[0]
    shifts = None
    if bpp == 32 and comp == 3:
        hdr = struct.unpack_from("<I", d, 14)[0]
        mpos = 14 + 40 if hdr >= 52 else 14 + hdr
        if mpos + 12 > len(d):
            raise ValueError("BMP cut short")
        rm, gm, bm = struct.unpack_from("<III", d, mpos)
        if not (rm and gm and bm):
            raise ValueError("unexpected BMP layout")
        if any((m >> ((m & -m).bit_length() - 1)) != 255 for m in (rm, gm, bm)):
            raise ValueError("unexpected BMP layout")
        shifts = tuple((m & -m).bit_length() - 1 for m in (rm, gm, bm))
    elif bpp not in (24, 32) or comp != 0:
        raise ValueError("unexpected BMP layout")
    top_down = h < 0
    h = abs(h)
    step = bpp // 8
    stride = (w * step + 3) & ~3
    if w <= 0 or h <= 0 or off < 26 or off + (h - 1) * stride + w * step > len(d):
        raise ValueError("BMP cut short")
    rows = []
    for y in range(h):
        src = off + y * stride
        row = bytearray(w * 3)
        if shifts:
            rs, gs, bs = shifts
            for x in range(w):
                v = struct.unpack_from("<I", d, src + x * 4)[0]
                row[x * 3:x * 3 + 3] = bytes(((v >> rs) & 255, (v >> gs) & 255, (v >> bs) & 255))
        else:
            for x in range(w):
                b, g, r = d[src + x * step], d[src + x * step + 1], d[src + x * step + 2]
                row[x * 3:x * 3 + 3] = bytes((r, g, b))
        rows.append(bytes(row))
    if not top_down:
        rows.reverse()
    return w, h, rows


def thumb_rows(src, size, tmp=None):
    if use_sips():
        own = tmp is None
        if own:
            fd, name = tempfile.mkstemp(suffix=".bmp")
            os.close(fd)
            tmp = name
        tmp = Path(tmp)
        try:
            r = subprocess.run(["sips", "-s", "format", "bmp", "-Z", str(size), str(src), "--out", str(tmp)], capture_output=True)
            if r.returncode != 0 or not tmp.exists():
                return None
            try:
                return bmp_pixels(tmp)
            except ValueError:
                return None
        finally:
            if own:
                try:
                    tmp.unlink()
                except OSError:
                    pass
    im = _open(src, size)
    if im is None:
        return None
    try:
        w, h = im.size
        if max(w, h) > size:
            im.thumbnail((size, size))
        elif max(w, h) < size:
            s = size / max(w, h)
            im = im.resize((max(1, round(w * s)), max(1, round(h * s))), _const(_pillow(), "Resampling", "BICUBIC"))
        im = _in_srgb(im)
        w, h = im.size
        raw = im.tobytes()
        return w, h, [raw[y * w * 3:(y + 1) * w * 3] for y in range(h)]
    except Exception:
        return None


def size_of(src):
    src = Path(src)
    if use_sips():
        try:
            r = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(src)],
                               capture_output=True, encoding="utf-8", errors="replace")
            import re
            w, h = re.search(r"pixelWidth:\s*(\d+)", r.stdout), re.search(r"pixelHeight:\s*(\d+)", r.stdout)
            if w and h:
                return int(w.group(1)), int(h.group(1))
        except OSError:
            pass
        return None
    Image = _pillow()
    if Image is None:
        return None
    try:
        if src.suffix.lower() in RAW and src.suffix.lower() not in HEIC:
            data = embedded_jpeg(src)
            if not data:
                return None
            with Image.open(io.BytesIO(data)) as im:
                w, h = im.size
                turn = im.getexif().get(0x0112)
            if not turn or turn == 1:
                turn = exif_read.read(src).get("orientation")
        else:
            with Image.open(src) as im:
                w, h = im.size
                turn = im.getexif().get(0x0112)
        return (h, w) if turn in (5, 6, 7, 8) else (w, h)
    except Exception:
        return None


def main():
    this_computer.utf8_output()
    args = sys.argv[1:]
    ok, how = ready()
    print(("Small pictures are made with: " + how) if ok else how)
    if args and args[0] == "--make":
        size = int(args[3]) if len(args) > 3 else 1000
        made = make_jpeg(args[1], args[2], size)
        print("made" if made else (why_not(args[1]) or "could not read that photo"), args[2])
        return 0 if made else 1
    for a in args:
        p = Path(a)
        if p.suffix.lower() in RAW and p.suffix.lower() not in HEIC:
            gen = _raw_jpegs(p)
            try:
                inside = [_jpeg_kind(d, 0) for d in gen]
            finally:
                gen.close()
            inside = [k for k in inside if k]
            print(f"{p.name}: " + ("JPEGs inside: " + ", ".join(f"{k[1]} x {k[2]}" for k in inside) if inside else "no JPEG found inside"))
        else:
            s = size_of(p)
            print(f"{p.name}: " + (f"{s[0]} x {s[1]}" if s else (why_not(p) or "could not be read here")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
