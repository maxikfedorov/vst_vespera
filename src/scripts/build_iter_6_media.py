#!/usr/bin/env python3
"""VESPERA Iteration 6 / 6.1 — brand media & NSIS banner preparation (numeric-only, read-only user/media).

Reads user/media/* read-only and writes:
  - docs/media/vespera_{hero,piano_editorial,macro_fholes,harmony_art}.jpg
    (web-optimized: max width 1600 px, JPEG q=86, no EXIF/ICC)
  - docs/media/vespera_avatar_512.png (512x512 LANCZOS)
  - assets/vespera.ico (7 DIB layers: 16, 24, 32, 48, 64, 128, 256 px)
  - installer/vespera_wizard_164x314.bmp (24-bit uncompressed RGB BMP)
  - installer/vespera_header_150x57.bmp  (24-bit uncompressed RGB BMP)
  - docs/iterations/iter_6/plots/installer_branding_preview.png (2-panel mock + zoomed BMPs)
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "user" / "media"
DOCS_MEDIA = ROOT / "docs" / "media"
ASSETS = ROOT / "assets"
ASSETS_FONTS = ROOT / "assets"
INSTALLER = ROOT / "installer"
PLOTS = ROOT / "docs" / "iterations" / "iter_6" / "plots"
ICO_PATH = ASSETS / "vespera.ico"
WIZARD_BMP = INSTALLER / "vespera_wizard_164x314.bmp"
HEADER_BMP = INSTALLER / "vespera_header_150x57.bmp"
PREVIEW_PNG = PLOTS / "installer_branding_preview.png"

WEB_SOURCES = {
    "vespera_hero.jpg": "vespera_hero.jpg",
    "vespera_piano_editorial.jpg": "vespera_piano_editorial.jpg",
    "vespera_macro_fholes.jpg": "vespera_macro_fholes.jpg",
    "vespera_harmony_art.jpg": "vespera_harmony_art.jpg",
}
MAX_WIDTH = 1600
JPEG_QUALITY = 86
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)
BRASS = (198, 161, 94)
GRAPHITE = (22, 20, 18)

PREVIEW_SIZE = (1920, 1200)
# Exact pasted regions used by both the builder and validate_iter_6.py:
# name -> (x, y, w, h, scale, source_bmp)
PREVIEW_BMP_REGIONS = {
    "wizard_in_welcome": (32, 66, 164, 314, 1, "vespera_wizard_164x314.bmp"),
    "header_in_components": (1724, 70, 150, 57, 1, "vespera_header_150x57.bmp"),
    "wizard_zoom_2x": (120, 512, 328, 628, 2, "vespera_wizard_164x314.bmp"),
    "header_zoom_4x": (1000, 600, 600, 228, 4, "vespera_header_150x57.bmp"),
}
PREVIEW_WINDOWS = {
    "welcome": (32, 32, 900, 420),
    "components": (988, 32, 900, 420),
}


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
        40, size, size * 2, 1, 32, 0, len(xor) + len(and_mask), 0, 0, 0, 0,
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
            0 if s >= 256 else s, 0 if s >= 256 else s, 0, 0, 1, 32, len(data), offset,
        )
        payload += data
        offset += len(data)
    dest.write_bytes(header + bytes(directory) + bytes(payload))
    return {
        "path": str(dest.relative_to(ROOT)),
        "bytes": dest.stat().st_size,
        "layers": [{"size": s, "format": "DIB", "bytes": len(data)} for s, data in entries],
    }


def save_bmp24(im: Image.Image, dest: Path) -> dict:
    rgb = im.convert("RGB")
    dest.parent.mkdir(parents=True, exist_ok=True)
    rgb.save(dest, format="BMP")
    return {"path": str(dest.relative_to(ROOT)), "size": list(rgb.size), "bytes": dest.stat().st_size}


def inspect_bmp(path: Path) -> dict:
    b = path.read_bytes()
    if len(b) < 54 or b[:2] != b"BM":
        raise ValueError("not BMP")
    file_size = struct.unpack_from("<I", b, 2)[0]
    pixel_off = struct.unpack_from("<I", b, 10)[0]
    dib_size, w, h, planes, bpp, comp, img_size = struct.unpack_from("<IiiHHII", b, 14)
    return {
        "file_size": file_size, "pixel_offset": pixel_off, "dib_size": dib_size,
        "width": w, "height": h, "planes": planes, "bpp": bpp,
        "compression": comp, "image_size": img_size, "bytes": len(b),
    }


def build_wizard_bmp() -> Image.Image:
    src = rgb_image(SRC / "vespera_poster_vertical.jpg")
    target_ratio = 164.0 / 314.0
    crop_w = int(round(src.height * target_ratio))
    crop_w = min(src.width, max(1, crop_w))
    left = (src.width - crop_w) // 2
    crop = src.crop((left, 0, left + crop_w, src.height))
    panel = crop.resize((164, 314), Image.LANCZOS)
    arr = np.asarray(panel, dtype=np.float32)
    # Subtle vertical darkening at the top/bottom edges for a clean cabinet-panel frame.
    y = np.linspace(0.0, 1.0, 314, dtype=np.float32)[:, None, None]
    vig = 0.84 + 0.16 * np.clip(np.sin(np.pi * y), 0.0, 1.0) ** 0.5
    arr = np.clip(arr * vig, 0, 255).astype(np.uint8)
    panel = Image.fromarray(arr)
    d = ImageDraw.Draw(panel)
    # 1 px antique-brass inner frame.
    d.rectangle([3, 3, 160, 310], outline=BRASS, width=1)
    return panel


def build_header_bmp() -> Image.Image:
    src = rgb_image(SRC / "vespera_macro_fholes.jpg")
    target_ratio = 150.0 / 57.0
    crop_h = int(round(src.width / target_ratio))
    crop_h = min(src.height, max(1, crop_h))
    top = (src.height - crop_h) // 2
    crop = src.crop((0, top, src.width, top + crop_h))
    panel = crop.resize((150, 57), Image.LANCZOS)
    arr = np.asarray(panel, dtype=np.float32)
    lum = arr.mean(axis=2, keepdims=True)
    # Dark graphite grade with warm gold highlights on the f-hole detail.
    graphite = np.array(GRAPHITE, dtype=np.float32)[None, None, :]
    dark = arr * 0.50 + graphite * 0.50
    detail = np.clip((lum - 55.0) / 120.0, 0.0, 1.0)
    gold_tint = np.array((216.0, 174.0, 94.0), dtype=np.float32)[None, None, :]
    out = dark + detail * (gold_tint - dark) * 0.22
    out = np.clip(out, 0, 255).astype(np.uint8)
    panel = Image.fromarray(out)
    d = ImageDraw.Draw(panel)
    d.line([(0, 56), (149, 56)], fill=BRASS, width=1)
    return panel


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(str(ASSETS_FONTS / name), size)
    except Exception:
        return ImageFont.load_default()


def build_preview(wizard: Image.Image, header: Image.Image) -> dict:
    PREVIEW_PNG.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", PREVIEW_SIZE, (18, 16, 14))
    d = ImageDraw.Draw(im)
    f_title = font("EBGaramond12-Bold.ttf", 30)
    f_head = font("UISans-Bold.ttf", 20)
    f_sub = font("UISans-Bold.ttf", 13)
    f_body = font("UISans-Regular.ttf", 12)
    f_cap = font("UISans-Bold.ttf", 15)
    f_small = font("UISans-Regular.ttf", 11)

    def draw_window(box: tuple[int, int, int, int], title: str, header_img: bool) -> None:
        x, y, w, h = box
        d.rectangle([x - 4, y - 4, x + w + 4, y + h + 4], fill=(10, 9, 8), outline=(58, 46, 28), width=1)
        # NSIS-like title bar
        d.rectangle([x, y, x + w - 1, y + 32], fill=(44, 40, 35))
        d.text((x + 12, y + 7), title, font=f_sub, fill=(238, 226, 204))
        # close button
        d.rectangle([x + w - 32, y + 5, x + w - 8, y + 26], fill=(64, 57, 48))
        d.text((x + w - 27, y + 6), "X", font=f_body, fill=(230, 220, 202))
        # white client area
        d.rectangle([x, y + 33, x + w - 1, y + h - 1], fill=(246, 244, 239))
        # footer strip
        d.line([(x, y + h - 46), (x + w - 1, y + h - 46)], fill=(208, 202, 190), width=1)
        d.rectangle([x, y + h - 45, x + w - 1, y + h - 1], fill=(238, 235, 228))
        if header_img:
            d.rectangle([x, y + 33, x + w - 1, y + 99], fill=(250, 249, 246))
            d.line([(x, y + 100), (x + w - 1, y + 100)], fill=(214, 208, 196), width=1)

    # Panel captions.
    d.text((32, 8), "VESPERA v1.0.0 — NSIS MUI2 installer branding preview", font=ImageFont.truetype(
        str(ASSETS_FONTS / "EBGaramond12-Bold.ttf"), 22), fill=(242, 227, 194))

    # --- Welcome page window ---
    draw_window(PREVIEW_WINDOWS["welcome"], "VESPERA 1.0.0 Setup — Welcome", False)
    wx, wy, _, _ = PREVIEW_WINDOWS["welcome"]
    # left wizard bitmap 164x314 at (32,66): relative (0,34)
    im.paste(wizard, (wx, wy + 34))
    d = ImageDraw.Draw(im)
    rx = wx + 164 + 30
    d.text((rx, wy + 62), "Welcome to VESPERA", font=f_title, fill=(34, 28, 22))
    d.text((rx, wy + 104), "by FEDOROV", font=f_head, fill=(142, 104, 48))
    d.text((rx, wy + 136), "Luthier Resonator, Embedded ML Sympathetic Harp", font=f_body, fill=(52, 46, 38))
    d.text((rx, wy + 156), "and Bright Stretch Reverb for Baritone & Guitar.", font=f_body, fill=(52, 46, 38))
    d.text((rx, wy + 196), "This wizard installs the 64-bit VST3 plugin and", font=f_body, fill=(70, 62, 52))
    d.text((rx, wy + 216), "the Standalone application on Windows x64.", font=f_body, fill=(70, 62, 52))
    d.text((rx, wy + 246), "Click Next to continue.", font=f_body, fill=(70, 62, 52))
    # buttons
    for label, bx in (("Next >", wx + 900 - 250), ("Cancel", wx + 900 - 160)):
        d.rectangle([bx, wy + 384, bx + 78, wy + 410], fill=(232, 228, 218), outline=(150, 142, 126))
        d.text((bx + 16, wy + 390), label, font=f_body, fill=(40, 34, 28))

    # --- Components / install page window ---
    draw_window(PREVIEW_WINDOWS["components"], "VESPERA 1.0.0 Setup — Components", True)
    cx, cy, cw, ch = PREVIEW_WINDOWS["components"]
    hx, hy, hw, hh, _, _ = PREVIEW_BMP_REGIONS["header_in_components"]
    im.paste(header, (hx, hy))
    d = ImageDraw.Draw(im)
    d.text((cx + 24, cy + 54), "Choose Components", font=f_head, fill=(34, 28, 22))
    d.text((cx + 24, cy + 79), "Choose which features of VESPERA you want to install.", font=f_body, fill=(82, 74, 62))
    d.line([(cx + 24, cy + 108), (cx + cw - 24, cy + 108)], fill=(208, 202, 190), width=1)
    comps = [
        ("VST3 Plugin (64-bit)", "Installs Vespera.vst3 to Common Files\\VST3", True),
        ("Standalone Application", "Installs Vespera.exe and Start Menu shortcuts", True),
        ("Desktop Shortcut", "Creates a VESPERA shortcut on the Desktop", False),
    ]
    for i, (name, desc, checked) in enumerate(comps):
        ry = cy + 126 + i * 64
        d.rectangle([cx + 30, ry, cx + 46, ry + 16], fill=(255, 255, 255), outline=(90, 84, 74))
        if checked:
            d.line([(cx + 33, ry + 8), (cx + 37, ry + 13), (cx + 44, ry + 3)], fill=(146, 104, 38), width=2)
        d.text((cx + 58, ry - 1), name, font=f_sub, fill=(34, 28, 22))
        d.text((cx + 58, ry + 20), desc, font=f_small, fill=(92, 84, 72))
    d.text((cx + 30, cy + 330), "Installation target:", font=f_small, fill=(92, 84, 72))
    d.text((cx + 30, cy + 346), "C:\\Program Files\\FEDOROV\\VESPERA\\", font=f_body, fill=(40, 34, 28))
    for label, bx in (("Install", cx + cw - 250), ("Cancel", cx + cw - 160)):
        d.rectangle([bx, cy + 384, bx + 78, cy + 410], fill=(232, 228, 218), outline=(150, 142, 126))
        d.text((bx + 18, cy + 390), label, font=f_body, fill=(40, 34, 28))

    # --- Zoomed BMP panels ---
    d.text((32, 472), "Branding BMP assets — 24-bit uncompressed RGB (no alpha)", font=f_cap, fill=(238, 222, 190))
    d.line([(32, 496), (1888, 496)], fill=(70, 58, 40), width=1)

    im.paste(wizard.resize((328, 314 * 2), Image.LANCZOS), (120, 512))
    d = ImageDraw.Draw(im)
    d.rectangle([120 - 4, 512 - 4, 120 + 328 + 3, 512 + 628 + 3], outline=(72, 58, 38), width=2)
    d.text((120, 1152), "installer/vespera_wizard_164x314.bmp  (164×314, shown 2×)", font=f_sub, fill=(232, 214, 176))

    im.paste(header.resize((600, 228), Image.LANCZOS), (1000, 600))
    d = ImageDraw.Draw(im)
    d.rectangle([1000 - 4, 600 - 4, 1000 + 600 + 3, 600 + 228 + 3], outline=(72, 58, 38), width=2)
    d.text((1000, 846), "installer/vespera_header_150x57.bmp  (150×57, shown 4×)", font=f_sub, fill=(232, 214, 176))

    d.text((1000, 540), "MUI2 Welcome / Finish panel (164×314)  +  Header image right (150×57)", font=f_cap, fill=(238, 222, 190))
    d.text((1000, 900), "Palette: graphite #161412, antique brass #C6A15E, champagne #F2E3C2", font=f_body, fill=(196, 180, 148))
    d.text((1000, 928), "Both BMPs are generated from read-only user/media artwork; no alpha channel; BI_RGB 24 bpp.", font=f_body, fill=(160, 148, 124))
    d.text((1000, 956), "Welcome title and component labels use the FEDOROV / VESPERA clean English voice.", font=f_body, fill=(160, 148, 124))

    im.save(PREVIEW_PNG, format="PNG", optimize=True)
    arr = np.asarray(im.convert("L"), dtype=np.float64)
    return {
        "path": str(PREVIEW_PNG.relative_to(ROOT)),
        "size": list(im.size),
        "bytes": PREVIEW_PNG.stat().st_size,
        "std": round(float(arr.std()), 3),
        "regions": {k: list(v) for k, v in PREVIEW_BMP_REGIONS.items()},
    }


def main() -> int:
    DOCS_MEDIA.mkdir(parents=True, exist_ok=True)
    report = {"web_images": {}, "avatar": {}, "ico": {}, "nsis_banners": {}, "preview": {}}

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

    wizard = build_wizard_bmp()
    header = build_header_bmp()
    report["nsis_banners"]["wizard"] = save_bmp24(wizard, WIZARD_BMP)
    report["nsis_banners"]["wizard"].update(inspect_bmp(WIZARD_BMP))
    report["nsis_banners"]["header"] = save_bmp24(header, HEADER_BMP)
    report["nsis_banners"]["header"].update(inspect_bmp(HEADER_BMP))
    report["preview"] = build_preview(wizard, header)

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
