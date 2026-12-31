#!/usr/bin/env python3
"""
Draw Bag of Coins and Coin Purse icons for the Coin of the Realm pack.

The coin atlas is 64x64, with 32x32 faces. These item textures are also
64x64 so the bag and purse can carry the same gold rim, top-left light,
and outline weight as cotr:coin. Purse fill states stay separate textures
selected by range_dispatch on custom_model_data.

Rebuild with:
    python3 tools/build_currency_icons.py
"""

from __future__ import annotations

import hashlib
import json
import math
import zipfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PACK_DIR = ROOT / "src/main/resources/cotr-pack"
ZIP_PATH = ROOT / "src/main/resources/cotr-resources.zip"
CONFIG_PATH = ROOT / "src/main/resources/config.yml"
PREVIEW_DIR = ROOT / "build/currency-previews"
ARTIFACT_DIR = Path("/opt/cursor/artifacts")

SIZE = 64

# Same gold family as tools/build_coin_assets.py.
OUTLINE = (74, 46, 8, 255)
RIM_DARK = (138, 90, 16, 255)
RIM_MID = (196, 140, 28, 255)
RIM_LIGHT = (236, 188, 56, 255)
RIM_HI = (255, 232, 140, 255)
FIELD_DARK = (184, 128, 28, 255)
FIELD_MID = (226, 172, 46, 255)
FIELD_LIGHT = (246, 204, 78, 255)
INK = (92, 54, 10, 255)
INK_DEEP = (62, 36, 8, 255)
CROWN_HI = (255, 244, 186, 255)
TRANSPARENT = (0, 0, 0, 0)

# Burlap / leather, kept in the coin's brown range.
BURLAP_DARK = (98, 62, 28, 255)
BURLAP_MID = (138, 90, 42, 255)
BURLAP_LIGHT = (176, 122, 58, 255)
BURLAP_HI = (206, 154, 82, 255)
BURLAP_STITCH = (72, 44, 18, 255)
LEATHER_DARK = (78, 46, 24, 255)
LEATHER_MID = (118, 72, 36, 255)
LEATHER_LIGHT = (154, 100, 50, 255)
LEATHER_HI = (184, 128, 68, 255)
CORD = (214, 168, 64, 255)
CORD_HI = (246, 214, 112, 255)
CORD_DARK = (150, 104, 28, 255)
# Richer leather for the closed purse, still in the bag and coin brown range.
PURSE_DARK = (86, 48, 26, 255)
PURSE_MID = (132, 76, 38, 255)
PURSE_LIGHT = (172, 108, 54, 255)
PURSE_HI = (204, 138, 74, 255)
PURSE_SEAM = (68, 38, 18, 255)
STITCH = (206, 158, 78, 255)
STITCH_HI = (236, 196, 112, 255)
# Dark cavity behind coins sitting in an open mouth.
INTERIOR = (48, 28, 12, 255)
INTERIOR_DEEP = (28, 16, 8, 255)
INTERIOR_LIP = (86, 52, 22, 255)


def new_canvas() -> Image.Image:
    return Image.new("RGBA", (SIZE, SIZE), TRANSPARENT)


def put(px, x: int, y: int, color) -> None:
    if 0 <= x < SIZE and 0 <= y < SIZE and color[3] > 0:
        px[x, y] = color


def blend_over(dst, src):
    if src[3] == 0:
        return dst
    if dst[3] == 0:
        return src
    return src


def light_amount(x: float, y: float, cx: float, cy: float, radius: float) -> float:
    """Top-left lighting, matching the coin atlas."""
    return (-(x - cx) - (y - cy)) / max(radius * 1.7, 1.0)


def shade_gold(light: float, rim: bool) -> tuple[int, int, int, int]:
    if rim:
        if light > 0.22:
            return RIM_HI
        if light > 0.02:
            return RIM_LIGHT
        if light > -0.18:
            return RIM_MID
        return RIM_DARK
    if light > 0.2:
        return FIELD_LIGHT
    if light > -0.05:
        return FIELD_MID
    return FIELD_DARK


def shade_cloth(light: float, leather: bool) -> tuple[int, int, int, int]:
    if leather:
        stops = (LEATHER_DARK, LEATHER_MID, LEATHER_LIGHT, LEATHER_HI)
    else:
        stops = (BURLAP_DARK, BURLAP_MID, BURLAP_LIGHT, BURLAP_HI)
    if light > 0.28:
        return stops[3]
    if light > 0.08:
        return stops[2]
    if light > -0.12:
        return stops[1]
    return stops[0]


def draw_mini_coin(px, cx: float, cy: float, radius: float, emblem: bool = True) -> None:
    """A small Coin of the Realm: raised rim, shaded field, optional crown pip."""
    r = radius
    for y in range(int(cy - r - 1), int(cy + r + 2)):
        for x in range(int(cx - r - 1), int(cx + r + 2)):
            dx = x + 0.5 - cx
            dy = y + 0.5 - cy
            dist = math.hypot(dx, dy)
            if dist > r:
                continue
            light = light_amount(x + 0.5, y + 0.5, cx, cy, r)
            if dist > r - 1.15:
                color = OUTLINE if light < 0.15 else RIM_DARK
                if dist < r - 0.35:
                    color = shade_gold(light, rim=True)
            else:
                color = shade_gold(light, rim=False)
            put(px, x, y, color)
    if emblem and r >= 5.5:
        # Tiny crown so the spilled coins read as COTR currency.
        ix, iy = int(round(cx)), int(round(cy))
        for ox in range(-2, 3):
            put(px, ix + ox, iy, INK)
        put(px, ix - 2, iy - 1, INK)
        put(px, ix, iy - 2, INK)
        put(px, ix + 2, iy - 1, INK)
        put(px, ix, iy - 1, CROWN_HI)


def draw_coin_edge(px, cx: float, cy: float, width: float, height: float) -> None:
    """A coin seen nearly edge-on, used for rims peeking from an open mouth."""
    for y in range(int(cy - height), int(cy + height + 1)):
        for x in range(int(cx - width), int(cx + width + 1)):
            nx = (x + 0.5 - cx) / width
            ny = (y + 0.5 - cy) / height
            if nx * nx + ny * ny > 1.0:
                continue
            light = light_amount(x + 0.5, y + 0.5, cx, cy, width)
            if abs(ny) > 0.55 or abs(nx) > 0.82:
                put(px, x, y, OUTLINE if light < 0.1 else RIM_DARK)
            else:
                put(px, x, y, shade_gold(light, rim=True))


def draw_tilted_coin(px, cx: float, cy: float, rx: float, ry: float, emblem: bool = False) -> None:
    """A coin tipped toward the viewer, so the face reads as an ellipse."""
    for y in range(int(cy - ry - 1), int(cy + ry + 2)):
        for x in range(int(cx - rx - 1), int(cx + rx + 2)):
            nx = (x + 0.5 - cx) / rx
            ny = (y + 0.5 - cy) / ry
            dist = math.hypot(nx, ny)
            if dist > 1.0:
                continue
            light = light_amount(x + 0.5, y + 0.5, cx, cy, max(rx, ry))
            if dist > 0.78:
                color = OUTLINE if light < 0.12 else shade_gold(light, rim=True)
            else:
                color = shade_gold(light, rim=False)
            put(px, x, y, color)
    if emblem and rx >= 4.5 and ry >= 3.2:
        ix, iy = int(round(cx)), int(round(cy))
        put(px, ix - 1, iy, INK)
        put(px, ix, iy, INK)
        put(px, ix + 1, iy, INK)
        put(px, ix, iy - 1, CROWN_HI)


def fill_sack_body(px, leather: bool, cx: float, cy: float, rx: float, ry: float,
                   neck_y: float, neck_rx: float) -> None:
    """Shaded sack or pouch with a cinched neck and a dark outline."""
    mask = [[False] * SIZE for _ in range(SIZE)]
    for y in range(SIZE):
        for x in range(SIZE):
            dx = (x + 0.5 - cx) / rx
            dy = (y + 0.5 - cy) / ry
            in_body = dx * dx + dy * dy <= 1.0 and y + 0.5 >= neck_y
            ndx = (x + 0.5 - cx) / neck_rx
            in_neck = abs(ndx) <= 1.0 and neck_y - 5 <= y + 0.5 <= neck_y + 3
            if in_neck:
                # Neck tapers toward the tie.
                taper = 0.72 + 0.28 * ((y + 0.5 - (neck_y - 5)) / 8.0)
                in_neck = abs(ndx) <= taper
            if in_body or in_neck:
                mask[y][x] = True

    for y in range(SIZE):
        for x in range(SIZE):
            if not mask[y][x]:
                continue
            edge = False
            for oy in (-1, 0, 1):
                for ox in (-1, 0, 1):
                    nx, ny = x + ox, y + oy
                    if not (0 <= nx < SIZE and 0 <= ny < SIZE) or not mask[ny][nx]:
                        edge = True
            # Combine top-left light with a soft center falloff so the sack
            # reads as a rounded volume instead of flat diagonal bands.
            light = light_amount(x + 0.5, y + 0.5, cx, cy, max(rx, ry))
            dx = (x + 0.5 - cx) / rx
            dy = (y + 0.5 - cy) / ry
            light -= 0.18 * (dx * dx + dy * dy)
            if edge:
                put(px, x, y, OUTLINE)
            else:
                color = shade_cloth(light, leather)
                # Sparse burlap weave, kept off the outline.
                if not leather and (x + y) % 5 == 0 and color == BURLAP_MID:
                    color = BURLAP_DARK
                put(px, x, y, color)


def draw_stitches(px, points) -> None:
    for i, (x, y) in enumerate(points):
        put(px, x, y, BURLAP_STITCH if i % 2 == 0 else INK_DEEP)


def draw_drawstring(px, cx: int, y: int, half_width: int, tails: bool = True) -> None:
    for x in range(cx - half_width, cx + half_width + 1):
        put(px, x, y, CORD_DARK)
        put(px, x, y + 1, CORD_HI if x <= cx else CORD)
        put(px, x, y + 2, CORD)
    # Knot and short bow loops.
    for dx, dy, color in (
        (-1, 1, CORD_HI), (0, 1, CORD), (1, 1, CORD),
        (-2, 2, CORD), (2, 2, CORD_DARK),
        (-1, 2, CORD_HI), (0, 2, CORD_DARK), (1, 2, CORD),
    ):
        put(px, cx + dx, y + dy, color)
    if tails:
        for i in range(5):
            put(px, cx - 2, y + 3 + i, CORD if i % 2 == 0 else CORD_DARK)
            put(px, cx - 1, y + 3 + i, CORD_HI if i == 0 else CORD)
            put(px, cx + 2, y + 3 + i, CORD)
            put(px, cx + 3, y + 3 + i, CORD_DARK if i % 2 else CORD)


def draw_emblem(px, cx: int, cy: int) -> None:
    """Small embossed crown-and-hammers mark on the sack."""
    for x in range(-4, 5):
        put(px, cx + x, cy - 2, INK_DEEP)
        put(px, cx + x, cy - 1, INK)
    for x, y in ((-4, -3), (-3, -3), (0, -4), (1, -4), (3, -3), (4, -3)):
        put(px, cx + x, cy + y, INK)
    put(px, cx, cy - 3, CROWN_HI)
    put(px, cx - 3, cy - 2, RIM_HI)
    put(px, cx + 3, cy - 2, RIM_HI)
    # Crossed hammer handles and heads.
    for i in range(5):
        put(px, cx - 2 + i, cy + 1 + i, (86, 52, 22, 255))
        put(px, cx + 2 - i, cy + 1 + i, (86, 52, 22, 255))
    for x in range(-5, -2):
        put(px, cx + x, cy + 1, INK)
        put(px, cx + x, cy + 2, FIELD_MID)
    for x in range(3, 6):
        put(px, cx + x, cy + 1, INK)
        put(px, cx + x, cy + 2, FIELD_MID)


def in_ellipse(x: int, y: int, cx: float, cy: float, rx: float, ry: float) -> bool:
    dx = (x + 0.5 - cx) / rx
    dy = (y + 0.5 - cy) / ry
    return dx * dx + dy * dy <= 1.0


def shade_open_body(px, mask, leather: bool, cx: float, cy: float, rx: float, ry: float) -> None:
    """Fill a body mask with top-left cloth or leather shading and a dark outline."""
    for y in range(SIZE):
        for x in range(SIZE):
            if not mask[y][x]:
                continue
            edge = False
            for oy in (-1, 0, 1):
                for ox in (-1, 0, 1):
                    nx, ny = x + ox, y + oy
                    if not (0 <= nx < SIZE and 0 <= ny < SIZE) or not mask[ny][nx]:
                        edge = True
            light = light_amount(x + 0.5, y + 0.5, cx, cy, max(rx, ry))
            dx = (x + 0.5 - cx) / rx
            dy = (y + 0.5 - cy) / ry
            light -= 0.18 * (dx * dx + dy * dy)
            if edge:
                put(px, x, y, OUTLINE)
            else:
                color = shade_cloth(light, leather)
                if not leather and (x + y) % 5 == 0 and color == BURLAP_MID:
                    color = BURLAP_DARK
                put(px, x, y, color)


def outline_mask(px, mask) -> None:
    """Trace a 1px dark outline around a filled mask."""
    for y in range(SIZE):
        for x in range(SIZE):
            if not mask[y][x]:
                continue
            for oy in (-1, 0, 1):
                for ox in (-1, 0, 1):
                    nx, ny = x + ox, y + oy
                    if not (0 <= nx < SIZE and 0 <= ny < SIZE) or not mask[ny][nx]:
                        put(px, x, y, OUTLINE)
                        break
                else:
                    continue
                break


def paint_mask(px, mask, leather: bool, cx: float, cy: float, radius: float, lift: float = 0.0) -> None:
    """Shade a cloth or leather mask with top-left light, then outline it."""
    for y in range(SIZE):
        for x in range(SIZE):
            if not mask[y][x]:
                continue
            light = light_amount(x + 0.5, y + 0.5, cx, cy, radius) + lift
            dx = (x + 0.5 - cx) / max(radius, 1.0)
            dy = (y + 0.5 - cy) / max(radius, 1.0)
            light -= 0.16 * (dx * dx + dy * dy)
            color = shade_cloth(light, leather)
            if not leather and (x + y) % 5 == 0 and color == BURLAP_MID:
                color = BURLAP_DARK
            put(px, x, y, color)
    outline_mask(px, mask)


def body_half_width(y: float, neck_y: float, bottom_y: float, max_rx: float) -> float:
    """
    Plump sack width by row.

    The body pinches at the neck, swells through the middle, and rounds off
    at the bottom with two soft side lobes.
    """
    if y < neck_y or y > bottom_y:
        return 0.0
    t = (y - neck_y) / max(bottom_y - neck_y, 1.0)
    if t < 0.18:
        width = 0.42 + 0.58 * (t / 0.18)
    elif t < 0.72:
        width = 1.0
    else:
        u = (t - 0.72) / 0.28
        width = math.sqrt(max(0.0, 1.0 - u * u * 0.92))
    # Soft lobes on the lower sides, matching the reference sack.
    if 0.55 < t < 0.92:
        width += 0.045 * math.sin((t - 0.55) / 0.37 * math.pi)
    return max_rx * width


def collar_wave(x: float, cx: float, rx: float) -> float:
    """Wavy ruffle height along the open collar."""
    return 3.0 * math.sin((x - cx) / max(rx, 1.0) * math.pi * 2.6)


def draw_twisted_rope(px, cx: int, y: int, half_width: int) -> None:
    """Thick gold rope cinched around the neck, with a visible twist."""
    for x in range(cx - half_width, cx + half_width + 1):
        twist = (x + y) % 3
        put(px, x, y, CORD_DARK)
        put(px, x, y + 1, CORD_HI if twist == 0 else CORD)
        put(px, x, y + 2, CORD if twist != 2 else CORD_DARK)
        put(px, x, y + 3, CORD_DARK)


def draw_bow_and_tails(px, knot_x: int, knot_y: int) -> None:
    """Bow on the right of the tie, with two hanging twisted tails."""
    # Two loops, drawn as small rings so the bow reads at 64px.
    for ox, oy, rx, ry in ((-4, 0, 3.2, 2.4), (4, 0, 3.2, 2.4)):
        for y in range(int(knot_y + oy - ry - 1), int(knot_y + oy + ry + 2)):
            for x in range(int(knot_x + ox - rx - 1), int(knot_x + ox + rx + 2)):
                nx = (x + 0.5 - (knot_x + ox)) / rx
                ny = (y + 0.5 - (knot_y + oy)) / ry
                dist = nx * nx + ny * ny
                if 0.45 <= dist <= 1.15:
                    put(px, x, y, CORD_HI if ny < 0 else CORD)
                elif dist < 0.45:
                    put(px, x, y, CORD_DARK)
    put(px, knot_x, knot_y, CORD_HI)
    put(px, knot_x + 1, knot_y, CORD)
    put(px, knot_x, knot_y + 1, CORD_DARK)
    # Two tails hanging down the right side of the sack.
    for i in range(13):
        twist = i % 3
        put(px, knot_x + 2, knot_y + 2 + i, CORD_HI if twist == 0 else CORD)
        put(px, knot_x + 3, knot_y + 2 + i, CORD_DARK if twist == 2 else CORD)
        put(px, knot_x + 6, knot_y + 3 + i, CORD if twist else CORD_HI)
        put(px, knot_x + 7, knot_y + 3 + i, CORD_DARK)


def draw_coin_pile(px, coins) -> None:
    """Draw overlapping flat coins, back to front."""
    for kind, cx, cy, a, b, emblem in coins:
        if kind == "face":
            draw_mini_coin(px, cx, cy, a, emblem=emblem)
        elif kind == "tilt":
            draw_tilted_coin(px, cx, cy, a, b, emblem=emblem)
        else:
            draw_coin_edge(px, cx, cy, a, b)


def draw_reference_sack(
    px,
    leather: bool,
    cx: float,
    neck_y: float,
    bottom_y: float,
    body_rx: float,
    collar_rx: float,
    open_mouth: bool,
    coins,
    emblem: bool,
) -> None:
    """
    Reference money-bag silhouette.

    Plump lobed body, cinched neck, thick rope with a right-side bow, and
    either a ruffled open collar full of coins or a gathered closed collar.
    """
    body = [[False] * SIZE for _ in range(SIZE)]
    for y in range(SIZE):
        half = body_half_width(y + 0.5, neck_y, bottom_y, body_rx)
        if half <= 0:
            continue
        for x in range(SIZE):
            if abs(x + 0.5 - cx) <= half:
                body[y][x] = True
    paint_mask(px, body, leather, cx, (neck_y + bottom_y) / 2.0, body_rx)

    collar_top = neck_y - (13 if open_mouth else 7)
    collar = [[False] * SIZE for _ in range(SIZE)]
    cavity = [[False] * SIZE for _ in range(SIZE)]
    front_lip = [[False] * SIZE for _ in range(SIZE)]

    for y in range(SIZE):
        for x in range(SIZE):
            wave = collar_wave(x + 0.5, cx, collar_rx) if open_mouth else 0.0
            if open_mouth:
                top = collar_top + wave
            else:
                # Closed collar is a gathered cap that pinches into the tie.
                dx = abs(x + 0.5 - cx) / max(collar_rx * 0.72, 1.0)
                top = collar_top + 3.2 * dx * dx
            # Wide at the ruffled rim, pinching down into the tied neck.
            t = 0.0 if neck_y <= collar_top else (y + 0.5 - collar_top) / (neck_y - collar_top)
            t = min(max(t, 0.0), 1.0)
            flare = collar_rx * (1.05 - 0.42 * t) if open_mouth else collar_rx * (0.78 - 0.28 * t)
            if y + 0.5 < top or y + 0.5 > neck_y + 1:
                continue
            if abs(x + 0.5 - cx) > flare:
                continue
            collar[y][x] = True
            if open_mouth and abs(x + 0.5 - cx) <= flare - 3.2 and y + 0.5 > top + 1.8:
                cavity[y][x] = True
            # Front lip is the near wavy rim, thick enough to hide coin bottoms.
            if open_mouth and y + 0.5 >= neck_y - 5 + wave * 0.2:
                front_lip[y][x] = True

    if open_mouth:
        back = [
            [collar[y][x] and not cavity[y][x] and not front_lip[y][x] for x in range(SIZE)]
            for y in range(SIZE)
        ]
        paint_mask(px, back, leather, cx, collar_top + 5, collar_rx, lift=-0.04)
        for y in range(SIZE):
            for x in range(SIZE):
                if cavity[y][x]:
                    depth = (y + 0.5 - collar_top) / 12.0
                    put(px, x, y, INTERIOR_DEEP if depth < 0.4 else INTERIOR)
        draw_coin_pile(px, coins)
        paint_mask(px, front_lip, leather, cx, neck_y - 2, collar_rx, lift=0.14)
    else:
        # Closed collar: gathered cloth pinched into the tie, with fold lines.
        paint_mask(px, collar, leather, cx, collar_top + 4, collar_rx, lift=0.02)
        for fold in (-6, -2, 2, 6):
            for y in range(int(collar_top + 3), int(neck_y)):
                put(px, int(cx + fold), y, LEATHER_DARK if leather else BURLAP_STITCH)

    rope_half = max(6, int(body_rx * 0.46))
    draw_twisted_rope(px, int(cx), int(neck_y), rope_half)
    draw_bow_and_tails(px, int(cx + rope_half - 1), int(neck_y + 1))
    if emblem:
        draw_emblem(px, int(cx - 3), int((neck_y + bottom_y) / 2.0) + 3)


def draw_bag() -> Image.Image:
    img = new_canvas()
    px = img.load()
    coins = (
        ("tilt", 20, 18, 5.2, 3.4, False),
        ("face", 27, 14, 5.6, 0, True),
        ("face", 36, 13, 5.8, 0, True),
        ("tilt", 44, 17, 5.0, 3.3, False),
        ("face", 23, 20, 5.2, 0, False),
        ("tilt", 31, 19, 5.4, 3.6, True),
        ("face", 39, 20, 5.2, 0, True),
        ("tilt", 33, 23, 4.8, 3.0, False),
    )
    draw_reference_sack(
        px,
        leather=False,
        cx=30,
        neck_y=30,
        bottom_y=58,
        body_rx=21,
        collar_rx=18,
        open_mouth=True,
        coins=coins,
        emblem=True,
    )
    return img


def shade_purse(light: float) -> tuple[int, int, int, int]:
    if light > 0.26:
        return PURSE_HI
    if light > 0.06:
        return PURSE_LIGHT
    if light > -0.14:
        return PURSE_MID
    return PURSE_DARK


def draw_dashed_stitch(px, points) -> None:
    for i, (x, y) in enumerate(points):
        if i % 2 == 0:
            put(px, x, y, STITCH_HI if i % 4 == 0 else STITCH)


def draw_eyelet(px, x: int, y: int) -> None:
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)):
        put(px, x + dx, y + dy, CORD_DARK)
    put(px, x, y, PURSE_SEAM)
    put(px, x - 1, y - 1, CORD_HI)


def draw_toggle(px, x: int, y: int) -> None:
    """Small gold cylinder at the end of a drawstring."""
    for dy in range(5):
        put(px, x - 1, y + dy, CORD_DARK)
        put(px, x, y + dy, CORD_HI if dy in (0, 2) else CORD)
        put(px, x + 1, y + dy, CORD)
        put(px, x + 2, y + dy, CORD_DARK)
    put(px, x, y, CORD_HI)
    put(px, x - 1, y + 4, OUTLINE)
    put(px, x + 2, y + 4, OUTLINE)


def closed_ruffle_top(x: float, cx: float, collar_top: float) -> float:
    """Scalloped closed rim: four rounded peaks with deeper valleys between them."""
    # Map x across the collar into a repeating lobe.
    period = 5.2
    phase = ((x - cx + 10.4) / period) % 1.0
    # Peak in the middle of each lobe, valley at the joins.
    lobe = math.sin(phase * math.pi)
    return collar_top + 3.6 * (1.0 - lobe)


def paint_closed_ruffle(collar, cx: float, collar_top: float, seam_y: float, collar_rx: float) -> None:
    """
    Closed gathered collar.

    A scalloped leather rim sits on a short gathered band that pinches into
    the seam. The mouth stays shut, so no interior or coins show.
    """
    for y in range(SIZE):
        for x in range(SIZE):
            top = closed_ruffle_top(x + 0.5, cx, collar_top)
            t = 0.0 if seam_y <= collar_top else (y + 0.5 - collar_top) / (seam_y - collar_top)
            t = min(max(t, 0.0), 1.0)
            flare = collar_rx * (1.06 - 0.20 * t)
            if top < 900 and y + 0.5 >= top and y + 0.5 <= seam_y + 1 and abs(x + 0.5 - cx) <= flare:
                collar[y][x] = True


def draw_purse_cord(px, x0: int, y0: int, x1: int, y1: int) -> None:
    """Gold cord from an eyelet down to its toggle, with a slight outward curve."""
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(steps + 1):
        t = i / steps
        # Bow outward a little so the cord hangs like the reference.
        x = int(round(x0 + (x1 - x0) * t + math.sin(t * math.pi) * (1.4 if x1 >= x0 else -1.4)))
        y = int(round(y0 + (y1 - y0) * t))
        put(px, x, y, CORD_HI if i % 2 == 0 else CORD)
        put(px, x + 1, y, CORD)
        put(px, x + 2, y, CORD_DARK)


def draw_purse(fill: str) -> Image.Image:
    """
    Closed leather coin purse.

    The collar stays gathered shut, so fill level is shown only by the body:
    empty sags, partial rounds, and full bulges. Loose coins are not drawn.
    """
    img = new_canvas()
    px = img.load()
    cx = 32.0
    collar_top = 7.0
    seam_y = 24.0
    if fill == "empty":
        body_rx, bottom_y = 14.0, 54.0
    elif fill == "partial":
        body_rx, bottom_y = 17.0, 56.0
    else:
        body_rx, bottom_y = 19.5, 58.0

    body = [[False] * SIZE for _ in range(SIZE)]
    collar = [[False] * SIZE for _ in range(SIZE)]

    # Rounded pouch body. Empty sits lower and narrower; full is a taut bulge.
    if fill == "empty":
        body_cy, body_ry = 40.0, 15.0
    elif fill == "partial":
        body_cy, body_ry = 40.5, 16.5
    else:
        body_cy, body_ry = 41.0, 18.0
    for y in range(SIZE):
        for x in range(SIZE):
            if y + 0.5 < seam_y - 0.5:
                continue
            dx = (x + 0.5 - cx) / body_rx
            dy = (y + 0.5 - body_cy) / body_ry
            # Empty pouches sag: flatten the top a little and drop the belly.
            if fill == "empty":
                dy = (y + 0.5 - body_cy) / (body_ry + (0.8 if y > body_cy else 0.0))
            if dx * dx + dy * dy <= 1.0:
                body[y][x] = True
    # Join the pouch to the seam so the collar does not float above the body.
    join_half = body_rx * (0.62 if fill == "empty" else 0.70)
    for y in range(int(seam_y) - 1, int(seam_y) + 4):
        for x in range(SIZE):
            if abs(x + 0.5 - cx) <= join_half:
                body[y][x] = True

    # Gathered ruffled collar, closed at the top.
    collar_rx = 11.4 if fill == "empty" else 12.6
    paint_closed_ruffle(collar, cx, collar_top, seam_y, collar_rx)

    silhouette = [[body[y][x] or collar[y][x] for x in range(SIZE)] for y in range(SIZE)]

    for y in range(SIZE):
        for x in range(SIZE):
            if not silhouette[y][x]:
                continue
            light = light_amount(x + 0.5, y + 0.5, cx, (seam_y + bottom_y) / 2.0, body_rx)
            dx = (x + 0.5 - cx) / body_rx
            dy = (y + 0.5 - (seam_y + bottom_y) / 2.0) / max(bottom_y - seam_y, 1.0)
            light -= 0.2 * (dx * dx + dy * dy)
            # Collar is the same leather, lifted only enough to read as gathered.
            if collar[y][x] and not body[y][x]:
                light += 0.04
            put(px, x, y, shade_purse(light))
    outline_mask(px, silhouette)

    # Seam band where the collar meets the body.
    for x in range(SIZE):
        if not silhouette[int(seam_y)][x]:
            continue
        put(px, x, int(seam_y), PURSE_SEAM)
        put(px, x, int(seam_y) + 1, PURSE_MID)
        if x % 2 == 0:
            put(px, x, int(seam_y) - 1, STITCH)

    # Dashed stitching just inside the rounded body edge.
    stitch_pts = []
    for y in range(int(seam_y) + 3, SIZE - 1):
        xs = [x for x in range(SIZE) if body[y][x]]
        if len(xs) < 6:
            continue
        stitch_pts.append((xs[0] + 2, y))
        stitch_pts.append((xs[-1] - 2, y))
    bottom_row = max((y for y in range(SIZE) if any(body[y])), default=0)
    xs = [x for x in range(SIZE) if body[bottom_row][x]]
    if xs:
        for x in range(xs[0] + 3, xs[-1] - 2):
            stitch_pts.append((x, bottom_row - 2))
    draw_dashed_stitch(px, stitch_pts)

    # Valley shadows between the closed ruffle lobes.
    for fold in (-6, -2, 2, 6):
        x = int(cx + fold)
        start = int(closed_ruffle_top(x + 0.5, cx, collar_top)) + 1
        for y in range(start, start + 5):
            if 0 <= x < SIZE and 0 <= y < SIZE and collar[y][x]:
                put(px, x, y, PURSE_DARK)

    if fill == "empty":
        # Soft wrinkles on the sagging empty body.
        for x, y in (
            (25, 33), (26, 34), (27, 35), (28, 36),
            (37, 36), (38, 37), (39, 38),
            (29, 43), (30, 44), (31, 45), (34, 46),
        ):
            if 0 <= x < SIZE and 0 <= y < SIZE and body[y][x]:
                put(px, x, y, PURSE_DARK)
                put(px, x + 1, y, PURSE_MID)

    # Two eyelets, cords, and gold toggles on the front.
    left_eye, right_eye = 27, 37
    eye_y = int(seam_y) + 4
    draw_eyelet(px, left_eye, eye_y)
    draw_eyelet(px, right_eye, eye_y)
    toggle_y = eye_y + (14 if fill == "full" else 12)
    draw_purse_cord(px, left_eye, eye_y + 1, left_eye - 1, toggle_y)
    draw_purse_cord(px, right_eye, eye_y + 1, right_eye + 1, toggle_y)
    draw_toggle(px, left_eye - 1, toggle_y)
    draw_toggle(px, right_eye + 1, toggle_y)
    return img


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def generated_model(texture: str) -> dict:
    return {
        "parent": "minecraft:item/generated",
        "textures": {"layer0": texture},
        "gui_light": "front",
    }


def write_previews(images: dict[str, Image.Image]) -> None:
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    try:
        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    for name, img in images.items():
        scaled = img.resize((512, 512), Image.NEAREST)
        preview = PREVIEW_DIR / f"{name}-512.png"
        scaled.save(preview)
        if ARTIFACT_DIR.is_dir():
            target = ARTIFACT_DIR / f"{name}-512.png"
            scaled.save(target)
            print(f"wrote {target}")
        print(f"wrote {preview}")


def rebuild_zip() -> str:
    files = [
        PACK_DIR / "pack.mcmeta",
        PACK_DIR / "assets/cotr/items/coin.json",
        PACK_DIR / "assets/cotr/items/coin_bag.json",
        PACK_DIR / "assets/cotr/items/coin_purse.json",
        PACK_DIR / "assets/cotr/models/item/coin.json",
        PACK_DIR / "assets/cotr/models/item/coin_bag.json",
        PACK_DIR / "assets/cotr/models/item/coin_purse.json",
        PACK_DIR / "assets/cotr/models/item/coin_purse_partial.json",
        PACK_DIR / "assets/cotr/models/item/coin_purse_full.json",
        PACK_DIR / "assets/cotr/textures/item/coin.png",
        PACK_DIR / "assets/cotr/textures/item/coin_bag.png",
        PACK_DIR / "assets/cotr/textures/item/coin_purse.png",
        PACK_DIR / "assets/cotr/textures/item/coin_purse_partial.png",
        PACK_DIR / "assets/cotr/textures/item/coin_purse_full.png",
    ]
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            if not path.is_file():
                raise SystemExit(f"missing pack file {path}")
            arcname = path.relative_to(PACK_DIR).as_posix()
            info = zipfile.ZipInfo(arcname)
            info.date_time = (2026, 9, 15, 0, 0, 0)
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, path.read_bytes())
    return hashlib.sha1(ZIP_PATH.read_bytes()).hexdigest()


def update_config_hash(digest: str) -> None:
    text = CONFIG_PATH.read_text(encoding="utf-8")
    lines = []
    replaced = False
    for line in text.splitlines():
        if line.strip().startswith("hash:"):
            lines.append(f'  hash: "{digest}"')
            replaced = True
        else:
            lines.append(line)
    if not replaced:
        raise SystemExit("config.yml is missing resource-pack.hash")
    CONFIG_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    textures = {
        "coin_bag": draw_bag(),
        "coin_purse": draw_purse("empty"),
        "coin_purse_partial": draw_purse("partial"),
        "coin_purse_full": draw_purse("full"),
    }
    tex_dir = PACK_DIR / "assets/cotr/textures/item"
    tex_dir.mkdir(parents=True, exist_ok=True)
    for name, img in textures.items():
        if img.size != (SIZE, SIZE):
            raise SystemExit(f"{name} is {img.size}, expected {(SIZE, SIZE)}")
        img.save(tex_dir / f"{name}.png", format="PNG")

    write_json(PACK_DIR / "assets/cotr/models/item/coin_bag.json", generated_model("cotr:item/coin_bag"))
    write_json(PACK_DIR / "assets/cotr/models/item/coin_purse.json", generated_model("cotr:item/coin_purse"))
    write_json(
        PACK_DIR / "assets/cotr/models/item/coin_purse_partial.json",
        generated_model("cotr:item/coin_purse_partial"),
    )
    write_json(
        PACK_DIR / "assets/cotr/models/item/coin_purse_full.json",
        generated_model("cotr:item/coin_purse_full"),
    )
    write_json(
        PACK_DIR / "assets/cotr/items/coin_bag.json",
        {"model": {"type": "minecraft:model", "model": "cotr:item/coin_bag"}},
    )
    write_json(
        PACK_DIR / "assets/cotr/items/coin_purse.json",
        {
            "model": {
                "type": "minecraft:range_dispatch",
                "property": "minecraft:custom_model_data",
                "index": 0,
                "fallback": {"type": "minecraft:model", "model": "cotr:item/coin_purse"},
                "entries": [
                    {
                        "threshold": 1,
                        "model": {"type": "minecraft:model", "model": "cotr:item/coin_purse_partial"},
                    },
                    {
                        "threshold": 2,
                        "model": {"type": "minecraft:model", "model": "cotr:item/coin_purse_full"},
                    },
                ],
            }
        },
    )

    digest = rebuild_zip()
    update_config_hash(digest)
    write_previews(textures)
    print(f"resource pack sha1 {digest}")


if __name__ == "__main__":
    main()
