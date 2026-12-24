#!/usr/bin/env python3
"""VESPERA Iteration 6 — brand media preparation (numeric-only, read-only user/media).

Reads user/media/* read-only and writes:
  - docs/media/vespera_{hero,piano_editorial,macro_fholes,harmony_art}.jpg
    (web-optimized: max width 1600 px, JPEG q=86, no EXIF/ICC)
  - docs/media/vespera_avatar_512.png (512x512 LANCZOS)
  - assets/vespera.ico (7 DIB layers: 16, 24, 32, 48, 64, 128, 256 px)
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "user" / "media"
DOCS_MEDIA = ROOT / "docs" / "media"
ASSETS = ROOT / "assets"
ICO_PATH = ASSETS / "vespera.ico"

WEB_SOURCES = {
    "vespera_hero.jpg": "vespera_hero.jpg",
    "vespera_piano_editorial.jpg": "vespera_piano_editorial.jpg",
    "vespera_macro_fholes.jpg": "vespera_macro_fholes.jpg",
    "vespera_harmony_art.jpg": "vespera_harmony_art.jpg",
}
MAX_WIDTH = 1600
JPEG_QUALITY = 86
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)


def rgb_image(path: Path) -> Image.Image:
    with Image.open(path) as im:
        fmt = im.format
        if fmt not in ("JPEG", "PNG"):
            raise SystemExit(f"unsupported source format {fmt} for {path}")
        return im.convert("RGB")


def dib_entry(im: Image.Image, size: int) -> bytes:
    """32-bit BGRA DIB icon entry (BITMAPINFOHEADER + XOR + AND mask), bottom-up."""
    rgba = im.convert("RGBA")
    if rgba.size != (size, size):
        rgba = rgba.resize((size, size), Image.LANCZOS)
    px = rgba.load()
    xor = bytearray()
    for y in range(size - 1, -1, -1):
        for x in range(size):
            r, g, b, a = px[x, y]
            xor += bytes((b, g, r, a))
    # 1-bit AND mask, rows padded to 32 bits, bottom-up; 0 = opaque, 1 = transparent.
    row_bytes = ((size + 31) // 32) * 4
    and_mask = bytearray(row_bytes * size)
    for y in range(size):
        src_y = size - 1 - y
        base = y * row_bytes
        for x in range(size):
            _, _, _, a = px[x, src_y]
            if a == 0:
                and_mask[base + x // 8] |= 1 << (7 - (x % 8))
    header = struct.pack(
        "<IiiHHIIiiII",
        40,                  # biSize
        size,                # biWidth
        size * 2,            # biHeight (XOR + AND)
        1,                   # biPlanes
        32,                  # biBitCount
        0,                   # biCompression = BI_RGB
        len(xor) + len(and_mask),
        0, 0, 0, 0,
    )
    return header + bytes(xor) + bytes(and_mask)


def write_ico(src: Image.Image, dest: Path) -> dict:
    entries: list[tuple[int, bytes]] = []
    for s in ICO_SIZES:
        entries.append((s, dib_entry(src, s)))
    header = struct.pack("<HHH", 0, 1, len(entries))
    offset = 6 + 16 * len(entries)
    directory = bytearray()
    payload = bytearray()
    for s, data in entries:
        directory += struct.pack(
            "<BBBBHHII",
            0 if s >= 256 else s,
            0 if s >= 256 else s,
            0,
            0,
            1,
            32,
            len(data),
            offset,
        )
        payload += data
        offset += len(data)
    dest.write_bytes(header + bytes(directory) + bytes(payload))
    return {
        "path": str(dest.relative_to(ROOT)),
        "bytes": dest.stat().st_size,
        "layers": [
            {"size": s, "format": "DIB", "bytes": len(data)} for s, data in entries
        ],
    }


def main() -> int:
    DOCS_MEDIA.mkdir(parents=True, exist_ok=True)
    report = {"web_images": {}, "avatar": {}, "ico": {}}

    for out_name, src_name in WEB_SOURCES.items():
        src_path = SRC / src_name
        im = rgb_image(src_path)
        if im.width > MAX_WIDTH:
            h = round(im.height * MAX_WIDTH / im.width)
            im = im.resize((MAX_WIDTH, h), Image.LANCZOS)
        out_path = DOCS_MEDIA / out_name
        im.save(out_path, format="JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)
        report["web_images"][out_name] = {
            "size": [im.width, im.height],
            "bytes": out_path.stat().st_size,
            "source": str(src_path.relative_to(ROOT)),
        }

    icon_src = rgb_image(SRC / "vespera_icon_src.jpg")
    if icon_src.width != icon_src.height:
        side = min(icon_src.size)
        left = (icon_src.width - side) // 2
        top = (icon_src.height - side) // 2
        icon_src = icon_src.crop((left, top, left + side, top + side))

    avatar = icon_src.resize((512, 512), Image.LANCZOS).convert("RGBA")
    avatar_path = DOCS_MEDIA / "vespera_avatar_512.png"
    avatar.save(avatar_path, format="PNG", optimize=True)
    report["avatar"] = {
        "path": str(avatar_path.relative_to(ROOT)),
        "size": [512, 512],
        "bytes": avatar_path.stat().st_size,
    }

    report["ico"] = write_ico(icon_src, ICO_PATH)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
