#!/usr/bin/env python3
"""Render 7C.3 Stage-1 review previews from vespera_ui_snapshot raw crops."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "build_linux" / "vespera_ui_snapshot"
ITER_DIR = ROOT / "docs" / "iterations" / "iter_7c3"
RAW_DIR = ITER_DIR / "_raw"
PLOTS = ITER_DIR / "plots"

FONT_BOLD = ROOT / "assets" / "UISans-Bold.ttf"
FONT_REG = ROOT / "assets" / "UISans-Regular.ttf"
FONT_DISPLAY = ROOT / "assets" / "EBGaramond12-Bold.ttf"

BG = (18, 16, 14)
CELL_BG = (26, 23, 19)
BORDER = (94, 76, 51)
IVORY = (231, 222, 203)
GOLD = (197, 162, 101)
HONEY = (233, 184, 114)


def font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def text_center(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str,
                fnt: ImageFont.FreeTypeFont, fill: tuple[int, int, int]) -> None:
    box = draw.textbbox((0, 0), text, font=fnt)
    w = box[2] - box[0]
    h = box[3] - box[1]
    draw.text((xy[0] - w // 2, xy[1] - h // 2 - box[1]), text, font=fnt, fill=fill)


def compose_halo_collage(percents: list[int], filename: str, title: str) -> Path:
    cell = 240
    gap = 14
    margin = 36
    header = 96
    row_label_h = 30
    row_gap = 18
    cols = len(percents)
    width = margin * 2 + cols * cell + (cols - 1) * gap
    height = header + 2 * (row_label_h + cell) + row_gap + 30
    canvas = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(canvas)

    f_title = font(FONT_DISPLAY, 30)
    f_col = font(FONT_BOLD, 24)
    f_row = font(FONT_REG, 17)
    draw.text((margin, 14), title, font=f_title, fill=IVORY)

    col_x = [margin + i * (cell + gap) for i in range(cols)]
    for i, pct in enumerate(percents):
        text_center(draw, (col_x[i] + cell // 2, 76), f"{pct}%", f_col, HONEY)

    rows = [
        ("WARMTH — pedal knob (hover, 2× crop)", "halo_pedal_{pct}.png"),
        ("OUT — gold console knob (hover, 2× crop)", "halo_out_{pct}.png"),
    ]
    for r, (label, pattern) in enumerate(rows):
        y_label = header + r * (row_label_h + cell + row_gap)
        y_img = y_label + row_label_h
        draw.text((margin, y_label), label, font=f_row, fill=GOLD)
        for i, pct in enumerate(percents):
            img = Image.open(RAW_DIR / pattern.format(pct=pct)).convert("RGB")
            img = img.resize((cell, cell), Image.LANCZOS)
            x = col_x[i]
            draw.rectangle([x - 1, y_img - 1, x + cell, y_img + cell], outline=BORDER)
            canvas.paste(img, (x, y_img))

    out = PLOTS / filename
    canvas.save(out, optimize=True)
    return out


def compose_harmony() -> Path:
    modes = [("raw", "RAW"), ("adapt", "ADAPT"), ("lock", "LOCK")]
    imgs = [(Image.open(RAW_DIR / f"harmony_{key}.png").convert("RGB"), lbl)
            for key, lbl in modes]
    cw, ch = imgs[0][0].size
    margin = 30
    gap = 16
    header = 84
    width = margin * 2 + 3 * cw + 2 * gap
    height = header + ch + 32
    canvas = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(canvas)
    draw.text((margin, 14), "HARMONY — NO SCRIM (RAW / ADAPT / LOCK, 2× CROP)",
              font=font(FONT_DISPLAY, 28), fill=IVORY)
    for i, (img, lbl) in enumerate(imgs):
        x = margin + i * (cw + gap)
        text_center(draw, (x + cw // 2, 64), lbl, font(FONT_BOLD, 22), HONEY)
        y = header
        draw.rectangle([x - 1, y - 1, x + cw, y + ch], outline=BORDER)
        canvas.paste(img, (x, y))
    out = PLOTS / "preview_harmony_no_scrim.png"
    canvas.save(out, optimize=True)
    return out


def compose_settings() -> Path:
    full = Image.open(RAW_DIR / "settings_full.png").convert("RGB")
    crop = Image.open(RAW_DIR / "settings_scale_crop.png").convert("RGB")
    margin = 28
    gap = 22
    header = 58
    width = margin * 2 + full.width + gap + max(crop.width, 420)
    height = header + full.height + 28
    canvas = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(canvas)
    draw.text((margin, 14), "SETTINGS POPOVER — ROOMY UI SCALE BUTTONS",
              font=font(FONT_DISPLAY, 28), fill=IVORY)
    canvas.paste(full, (margin, header))
    draw.rectangle([margin - 1, header - 1, margin + full.width, header + full.height],
                   outline=BORDER)

    rx = margin + full.width + gap
    draw.text((rx, header), "UI SCALE BLOCK (2× CROP)", font=font(FONT_BOLD, 18), fill=GOLD)
    cy = header + 34
    canvas.paste(crop, (rx, cy))
    draw.rectangle([rx - 1, cy - 1, rx + crop.width, cy + crop.height], outline=BORDER)

    f_note = font(FONT_REG, 16)
    notes = [
        "SettingsPopover rect: x=632, y=92, w=282, h=376 (right=914)",
        "5 rounded rectangles on their own full-width row",
        "Each button: 46 × 26 px, corner radius 4.8 px, gap 5 px",
        "Button font: 11.8 px bold; label font: 11.5 px",
        "Colors: graphite #201C17, active honey #E9B872, brass border",
    ]
    ny = cy + crop.height + 26
    for line in notes:
        draw.text((rx, ny), line, font=f_note, fill=(206, 196, 176))
        ny += 26

    out = PLOTS / "preview_settings_scale_buttons.png"
    canvas.save(out, optimize=True)
    return out


def compose_about() -> Path:
    img = Image.open(RAW_DIR / "about_full.png").convert("RGB")
    out = PLOTS / "preview_about_larger_font.png"
    img.save(out, optimize=True)
    return out


def main() -> int:
    PLOTS.mkdir(parents=True, exist_ok=True)
    if RAW_DIR.exists():
        shutil.rmtree(RAW_DIR)
    RAW_DIR.mkdir(parents=True)
    cmd = [str(BIN), "--iter7c3-previews", str(RAW_DIR.relative_to(ROOT))]
    subprocess.run(cmd, cwd=ROOT, check=True)
    outputs = [
        compose_halo_collage([10, 20, 30, 40, 50, 60],
                             "preview_halo_collage_10_to_60.png",
                             "KNOB HALO INTENSITY — 10% .. 60% OF 7C.2 LEVEL"),
        compose_halo_collage(list(range(50, 101, 5)),
                             "preview_halo_collage_50_to_100_step5.png",
                             "KNOB HALO INTENSITY — 50% .. 100% (STEP 5%) OF 7C.2 LEVEL"),
        compose_harmony(),
        compose_settings(),
        compose_about(),
    ]
    shutil.rmtree(RAW_DIR, ignore_errors=True)
    for p in outputs:
        print(f"{p}  ({p.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
