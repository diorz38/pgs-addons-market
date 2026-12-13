#!/usr/bin/env python3
"""Generate real GeoJSON thumbnail and preview PNGs for pgs-addons-market.

Reads each `.pgsaddon` zip referenced by `registry.json`, renders:
  - previews/<id>-thumb.png   (520x170 compact banner thumbnail for market cards)
  - previews/<id>-preview.png (960x540 detailed map preview for the popup window)
and updates `thumbnail_url` and `preview_urls` in `registry.json`.
"""

from __future__ import annotations

import json
import math
import zipfile
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT / "registry.json"
ADDONS_DIR = ROOT / "addons"
PREVIEWS_DIR = ROOT / "previews"
BASE_URL = "https://diorz38.github.io/pgs-addons-market/previews"

PALETTE = [
    (16, 185, 129),
    (14, 165, 233),
    (59, 130, 246),
    (20, 184, 166),
    (34, 197, 94),
    (99, 102, 241),
    (6, 182, 212),
    (52, 211, 153),
    (56, 189, 248),
    (45, 212, 191),
]


def iter_rings(geometry: dict) -> Iterable[list[tuple[float, float]]]:
    if not geometry:
        return
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "Polygon":
        for ring in coords:
            if len(ring) >= 3:
                yield [(float(pt[0]), float(pt[1])) for pt in ring]
    elif gtype == "MultiPolygon":
        for poly in coords:
            for ring in poly:
                if len(ring) >= 3:
                    yield [(float(pt[0]), float(pt[1])) for pt in ring]


def load_addon_shapes(addon_zip: Path) -> tuple[list[tuple[str, list[list[tuple[float, float]]]]], int]:
    """Returns ([(district_name, [ring, ...]), ...], total_feature_count)."""
    districts: list[tuple[str, list[list[tuple[float, float]]]]] = []
    total_features = 0
    with zipfile.ZipFile(addon_zip, "r") as zf:
        geojson_names = sorted(n for n in zf.namelist() if n.lower().endswith(".geojson"))
        for name in geojson_names:
            try:
                data = json.loads(zf.read(name).decode("utf-8"))
            except Exception:
                continue
            rings: list[list[tuple[float, float]]] = []
            features = data.get("features") or []
            total_features += len(features)
            for feat in features:
                geom = feat.get("geometry")
                if geom:
                    rings.extend(iter_rings(geom))
            if rings:
                stem = Path(name).stem
                if stem.lower().endswith("_desa"):
                    stem = stem[:-5]
                districts.append((stem.replace("_", " "), rings))
    return districts, total_features


def compute_bounds(districts: list[tuple[str, list[list[tuple[float, float]]]]]) -> tuple[float, float, float, float]:
    xs: list[float] = []
    ys: list[float] = []
    for _, rings in districts:
        for ring in rings:
            for x, y in ring:
                xs.append(x)
                ys.append(y)
    return min(xs), min(ys), max(xs), max(ys)


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def draw_gradient_bg(img: Image.Image, top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int]) -> None:
    w, h = img.size
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(h - 1, 1)
        r = int(top_rgb[0] + (bot_rgb[0] - top_rgb[0]) * t)
        g = int(top_rgb[1] + (bot_rgb[1] - top_rgb[1]) * t)
        b = int(top_rgb[2] + (bot_rgb[2] - top_rgb[2]) * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))


def draw_districts_map(
    canvas: Image.Image,
    districts: list[tuple[str, list[list[tuple[float, float]]]]],
    box: tuple[int, int, int, int],
    outline_width: int = 1,
    alpha_fill: int = 205,
) -> None:
    x0, y0, x1, y1 = box
    bw = max(1, x1 - x0)
    bh = max(1, y1 - y0)
    minx, miny, maxx, maxy = compute_bounds(districts)
    dx = max(maxx - minx, 1e-6)
    dy = max(maxy - miny, 1e-6)
    # Approximate equirectangular aspect adjustment around Java latitude (~-6.9 deg)
    mid_lat = (miny + maxy) * 0.5
    cos_lat = max(0.2, math.cos(math.radians(mid_lat)))
    scale = min(bw / (dx * cos_lat), bh / dy)
    draw_w = dx * cos_lat * scale
    draw_h = dy * scale
    ox = x0 + (bw - draw_w) * 0.5
    oy = y0 + (bh - draw_h) * 0.5

    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)

    for idx, (_, rings) in enumerate(districts):
        rgb = PALETTE[idx % len(PALETTE)]
        fill = (rgb[0], rgb[1], rgb[2], alpha_fill)
        outline = (15, 23, 42, 165)
        for ring in rings:
            pts = [(ox + (x - minx) * cos_lat * scale, oy + (maxy - y) * scale) for x, y in ring]
            if len(pts) >= 3:
                odraw.polygon(pts, fill=fill, outline=outline, width=outline_width)

    canvas.alpha_composite(overlay)


def draw_pill_badge(
    canvas: Image.Image,
    box: tuple[int, int, int, int],
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    radius: int,
    fill_rgba: tuple[int, int, int, int],
    outline_rgba: tuple[int, int, int, int],
    text_rgb: tuple[int, int, int],
    outline_width: int = 1,
) -> None:
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    odraw.rounded_rectangle(list(box), radius=radius, fill=fill_rgba, outline=outline_rgba, width=outline_width)
    cx = (box[0] + box[2]) * 0.5
    cy = (box[1] + box[3]) * 0.5
    odraw.text((cx, cy), text, font=font, fill=(text_rgb[0], text_rgb[1], text_rgb[2], 255), anchor="mm")
    canvas.alpha_composite(overlay)


def render_thumbnail(
    out_path: Path,
    name: str,
    districts: list[tuple[str, list[list[tuple[float, float]]]]],
    total_features: int,
) -> None:
    # 2x supersampled for smooth polygon edges
    w, h = 1040, 340
    img = Image.new("RGBA", (w, h), (15, 23, 42, 255))
    draw_gradient_bg(img, (15, 23, 42), (17, 36, 56))
    draw = ImageDraw.Draw(img)

    # Subtle accent bar on left
    draw.rectangle([0, 0, 10, h], fill=(16, 185, 129, 255))

    # Map on right half
    if districts:
        draw_districts_map(img, districts, (540, 24, 1012, 316), outline_width=1, alpha_fill=215)

    # Short display title
    short_name = name.replace("Peta Wilayah ", "")
    font_badge = load_font(22, bold=True)
    font_title = load_font(38, bold=True)
    font_sub = load_font(24, bold=False)

    # Badge pill
    draw_pill_badge(
        img,
        (40, 42, 198, 82),
        "GeoJSON",
        font_badge,
        radius=18,
        fill_rgba=(16, 185, 129, 46),
        outline_rgba=(16, 185, 129, 190),
        text_rgb=(110, 231, 183),
        outline_width=2,
    )

    # Title (wrap if too long)
    words = short_name.split()
    lines: list[str] = []
    cur = ""
    for word in words:
        cand = f"{cur} {word}".strip()
        if draw.textlength(cand, font=font_title) <= 470 or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)

    ty = 112
    for line in lines[:2]:
        draw.text((40, ty), line, font=font_title, fill=(248, 250, 252, 255))
        ty += 48

    meta = f"{len(districts)} kecamatan · {total_features} desa"
    draw.text((40, h - 62), meta, font=font_sub, fill=(148, 163, 184, 255))

    final = img.resize((520, 170), Image.Resampling.LANCZOS).convert("RGB")
    final.save(out_path, format="PNG", optimize=True)


def render_preview(
    out_path: Path,
    name: str,
    author: str,
    districts: list[tuple[str, list[list[tuple[float, float]]]]],
    total_features: int,
) -> None:
    w, h = 960, 540
    img = Image.new("RGBA", (w, h), (15, 23, 42, 255))
    draw_gradient_bg(img, (15, 23, 42), (17, 36, 56))
    draw = ImageDraw.Draw(img)

    # Top header bar
    draw.rectangle([0, 0, w, 78], fill=(15, 23, 42, 255))
    draw.line([(0, 78), (w, 78)], fill=(51, 65, 85, 255), width=1)
    draw.rectangle([0, 0, w, 4], fill=(16, 185, 129, 255))

    font_title = load_font(26, bold=True)
    font_sub = load_font(15, bold=False)
    font_badge = load_font(13, bold=True)
    font_foot = load_font(13, bold=False)

    draw.text((28, 18), name, font=font_title, fill=(248, 250, 252, 255))
    draw.text((28, 50), f"{len(districts)} Kecamatan · {total_features} Batas Desa · {author or 'PGS Add-ons'}", font=font_sub, fill=(148, 163, 184, 255))

    # Pill badge on right
    draw_pill_badge(
        img,
        (w - 134, 24, w - 28, 54),
        "GeoJSON Map",
        font_badge,
        radius=14,
        fill_rgba=(16, 185, 129, 46),
        outline_rgba=(16, 185, 129, 190),
        text_rgb=(110, 231, 183),
        outline_width=1,
    )

    # Map canvas frame
    draw.rounded_rectangle([28, 96, w - 28, h - 46], radius=10, fill=(22, 33, 52, 255), outline=(51, 65, 85, 255), width=1)

    if districts:
        draw_districts_map(img, districts, (52, 114, w - 52, h - 64), outline_width=1, alpha_fill=220)

    # Subtle grid dots/footer note
    draw.text((28, h - 30), "Sumber: BIG (Badan Informasi Geospasial) — disederhanakan untuk Cover & Choropleth PGS", font=font_foot, fill=(100, 116, 139, 255))

    img.convert("RGB").save(out_path, format="PNG", optimize=True)


def main() -> None:
    PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8-sig"))
    addons = registry.get("addons") or []
    updated = 0

    for entry in addons:
        addon_id = entry["id"]
        zip_path = ADDONS_DIR / f"{addon_id}.pgsaddon"
        if not zip_path.is_file():
            print(f"[skip] missing {zip_path.name}")
            continue
        districts, total_features = load_addon_shapes(zip_path)
        thumb_name = f"{addon_id}-thumb.png"
        prev_name = f"{addon_id}-preview.png"

        render_thumbnail(PREVIEWS_DIR / thumb_name, entry.get("name", addon_id), districts, total_features)
        render_preview(PREVIEWS_DIR / prev_name, entry.get("name", addon_id), entry.get("author", ""), districts, total_features)

        entry["thumbnail_url"] = f"{BASE_URL}/{thumb_name}"
        entry["preview_urls"] = [f"{BASE_URL}/{prev_name}"]
        updated += 1
        print(f"[ok] {addon_id}: {len(districts)} districts, {total_features} features")

    REGISTRY_PATH.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Done: updated {updated}/{len(addons)} entries in {REGISTRY_PATH}")


if __name__ == "__main__":
    main()
