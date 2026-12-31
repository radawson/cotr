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


def draw_loose_drawstring(px, cx: int, y: int, half_width: int) -> None:
    """Gold cord left loose under an open lip, sagging instead of cinched."""
    for x in range(cx - half_width, cx + half_width + 1):
        # Sag toward the middle so the cord reads as untied.
        sag = 2 if abs(x - cx) <= 3 else (1 if abs(x - cx) <= half_width - 3 else 0)
        put(px, x, y + sag, CORD_DARK)
        put(px, x, y + 1 + sag, CORD_HI if x < cx else CORD)
        put(px, x, y + 2 + sag, CORD)
    # Loose ends hanging from each side of the lip.
    for i in range(7):
        put(px, cx - half_width, y + 2 + i, CORD_DARK)
        put(px, cx - half_width + 1, y + 2 + i, CORD_HI if i < 2 else CORD)
        put(px, cx + half_width - 1, y + 2 + i, CORD)
        put(px, cx + half_width, y + 2 + i, CORD_DARK)


def draw_open_mouth(
    px,
    leather: bool,
    body_cx: float,
    body_cy: float,
    body_rx: float,
    body_ry: float,
    mouth_cx: float,
    mouth_cy: float,
    mouth_rx: float,
    mouth_ry: float,
    coins,
) -> None:
    """
    Open sack or pouch: flared mouth, dark interior, coins behind the front lip.

    The body is cut off at the mouth so the top stays open. Coins are drawn
    after the cavity and before the front lip, so the lip hides their lower
    edges the way a real bag rim would.
    """
    lip_outer_rx = mouth_rx + 1.8
    lip_outer_ry = mouth_ry + 2.2
    lip_inner_rx = mouth_rx - 0.6
    lip_inner_ry = max(mouth_ry - 1.1, 2.4)

    body = [[False] * SIZE for _ in range(SIZE)]
    cavity = [[False] * SIZE for _ in range(SIZE)]
    front_lip = [[False] * SIZE for _ in range(SIZE)]
    back_lip = [[False] * SIZE for _ in range(SIZE)]

    for y in range(SIZE):
        for x in range(SIZE):
            in_body = in_ellipse(x, y, body_cx, body_cy, body_rx, body_ry)
            # Body starts just under the mouth so the top stays open and wide.
            if in_body and y + 0.5 >= mouth_cy + 1:
                body[y][x] = True
            in_outer = in_ellipse(x, y, mouth_cx, mouth_cy, lip_outer_rx, lip_outer_ry)
            in_inner = in_ellipse(x, y, mouth_cx, mouth_cy, lip_inner_rx, lip_inner_ry)
            if in_outer and not in_inner:
                if y + 0.5 >= mouth_cy - 0.4:
                    front_lip[y][x] = True
                else:
                    back_lip[y][x] = True
            # Cavity is the open ellipse, including the space coins sit in.
            if in_ellipse(x, y, mouth_cx, mouth_cy, lip_inner_rx, lip_inner_ry + 0.4):
                cavity[y][x] = True
            # Flared cheeks connect the wide lip to the sack.
            if in_outer and y + 0.5 >= mouth_cy - 1 and y + 0.5 <= mouth_cy + lip_outer_ry:
                body[y][x] = True

    silhouette = [
        [body[y][x] or back_lip[y][x] or front_lip[y][x] for x in range(SIZE)]
        for y in range(SIZE)
    ]
    shade_open_body(px, silhouette, leather, body_cx, body_cy, body_rx, body_ry)

    # Dark interior behind the coins, deeper at the back of the mouth.
    for y in range(SIZE):
        for x in range(SIZE):
            if not cavity[y][x]:
                continue
            depth = (y + 0.5 - (mouth_cy - lip_inner_ry)) / max(lip_inner_ry * 2.0, 1.0)
            put(px, x, y, INTERIOR_DEEP if depth < 0.4 else INTERIOR)

    def paint_lip(mask, front: bool) -> None:
        for y in range(SIZE):
            for x in range(SIZE):
                if not mask[y][x]:
                    continue
                light = light_amount(x + 0.5, y + 0.5, mouth_cx, mouth_cy, lip_outer_rx)
                if front:
                    # Front lip is the near rim: lighter on the top edge, shaded below.
                    color = shade_cloth(light + 0.18, leather)
                    if y + 0.5 > mouth_cy + lip_outer_ry - 1.6:
                        color = shade_cloth(light - 0.2, leather)
                else:
                    color = shade_cloth(light - 0.16, leather)
                put(px, x, y, color)
                # Outline the outer rim and the inner lip edge.
                for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = x + ox, y + oy
                    outside = not (0 <= nx < SIZE and 0 <= ny < SIZE) or not (
                        silhouette[ny][nx] or cavity[ny][nx]
                    )
                    inner = 0 <= nx < SIZE and 0 <= ny < SIZE and cavity[ny][nx]
                    if outside or (front and inner and oy == -1):
                        put(px, x, y, OUTLINE)
                        break

    paint_lip(back_lip, front=False)
    coins(px)
    paint_lip(front_lip, front=True)


def draw_bag() -> Image.Image:
    img = new_canvas()
    px = img.load()

    def coins(px) -> None:
        # Coins sit in the opening. Lower coins are drawn last so the front
        # lip can cover their bottoms and leave a modest mound above the rim.
        draw_coin_edge(px, 23, 27, 5.2, 1.9)
        draw_tilted_coin(px, 29, 25, 5.8, 4.0, emblem=True)
        draw_mini_coin(px, 36, 23, 6.0, emblem=True)
        draw_tilted_coin(px, 42, 26, 5.2, 3.6, emblem=False)
        draw_coin_edge(px, 26, 30, 4.8, 1.8)
        draw_mini_coin(px, 33, 28, 5.6, emblem=True)
        draw_tilted_coin(px, 39, 30, 5.0, 3.4, emblem=False)

    draw_open_mouth(
        px,
        leather=False,
        body_cx=32,
        body_cy=43,
        body_rx=19,
        body_ry=15,
        mouth_cx=32,
        mouth_cy=26,
        mouth_rx=15,
        mouth_ry=7,
        coins=coins,
    )

    draw_stitches(px, [(17, y) for y in range(36, 52, 2)])
    draw_stitches(px, [(46, y) for y in range(36, 52, 2)])
    draw_stitches(px, [(x, 53) for x in range(22, 43, 2)])
    draw_emblem(px, 32, 43)
    draw_loose_drawstring(px, 32, 34, 13)
    return img


def draw_purse(fill: str) -> Image.Image:
    img = new_canvas()
    px = img.load()
    if fill == "empty":
        # Empty purses stay cinched; only filled purses open at the mouth.
        fill_sack_body(px, leather=True, cx=32, cy=40, rx=13, ry=14, neck_y=28, neck_rx=7)
        draw_drawstring(px, 32, 26, 6, tails=True)
        return img

    if fill == "partial":
        def coins(px) -> None:
            # A few coins just visible at the rim, mostly behind the front lip.
            draw_coin_edge(px, 26, 28, 5.0, 2.0)
            draw_tilted_coin(px, 33, 27, 5.2, 3.4, emblem=True)
            draw_coin_edge(px, 39, 28, 4.6, 1.9)

        draw_open_mouth(
            px,
            leather=True,
            body_cx=32,
            body_cy=43,
            body_rx=15,
            body_ry=13,
            mouth_cx=32,
            mouth_cy=28,
            mouth_rx=12,
            mouth_ry=6,
            coins=coins,
        )
        draw_loose_drawstring(px, 32, 34, 10)
        return img

    def coins(px) -> None:
        # Modest mound inside the open purse. Front coins drop behind the lip.
        draw_coin_edge(px, 25, 28, 4.6, 1.8)
        draw_tilted_coin(px, 30, 26, 5.2, 3.5, emblem=True)
        draw_mini_coin(px, 36, 24, 5.4, emblem=True)
        draw_tilted_coin(px, 41, 27, 4.6, 3.2, emblem=False)
        draw_coin_edge(px, 28, 30, 4.4, 1.7)
        draw_mini_coin(px, 34, 29, 5.0, emblem=False)

    draw_open_mouth(
        px,
        leather=True,
        body_cx=32,
        body_cy=44,
        body_rx=16,
        body_ry=13,
        mouth_cx=32,
        mouth_cy=28,
        mouth_rx=13,
        mouth_ry=6.5,
        coins=coins,
    )
    draw_loose_drawstring(px, 32, 35, 11)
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
