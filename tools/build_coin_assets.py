#!/usr/bin/env python3
"""
Build the Coin of the Realm resource-pack assets.

The plugin has a single gold denomination. This script draws the coin
textures, writes a solid 3D model (round silhouette, raised rim, closed
edge), updates pack metadata, rebuilds cotr-resources.zip, and renders
preview images used to check the look from the GUI, the side, and in hand.

Minecraft item models are axis-aligned boxes, so the disc is approximated
with thin horizontal slices. Every element includes all six faces so the
coin never looks hollow from the side.

UV coordinates stay in Minecraft's 0-16 space. texture_size is omitted
because vanilla ignores it and treats UVs as fractions of the full image.
"""

from __future__ import annotations

import hashlib
import json
import math
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PACK_DIR = ROOT / "src/main/resources/cotr-pack"
ZIP_PATH = ROOT / "src/main/resources/cotr-resources.zip"
CONFIG_PATH = ROOT / "src/main/resources/config.yml"
# Previews stay inside the checkout so a normal rebuild does not need the
# agent artifact directory. When that directory is present, copies are
# written there as well for the pull request.
PREVIEW_DIR = ROOT / "build/coin-previews"
ARTIFACT_DIR = Path("/opt/cursor/artifacts")

# The plugin builds against Paper 26.1.2 and the task target is 26.3.
# These ranges use the 26.3 pack.mcmeta schema and still load on 26.1.2.
RESOURCE_MIN_FORMAT = 84
RESOURCE_MAX_FORMAT = 97
DATA_MIN_FORMAT = [101, 1]
DATA_MAX_FORMAT = 121

# Atlas is 64x64 so each face can be 32x32 and stay crisp in the inventory.
ATLAS = 64
FACE = 32

# Gold palette sampled to read clearly at Minecraft item scale.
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
HANDLE = (86, 52, 22, 255)
HANDLE_HI = (128, 82, 36, 255)
HEAD = (232, 196, 78, 255)
HEAD_DARK = (156, 108, 24, 255)
TRANSPARENT = (0, 0, 0, 0)

# Model space: 16 units is one block. The coin sits in the middle of that cube.
CX = 8.0
CY = 8.0
OUTER_R = 6.0
INNER_R = 4.85
SLICE = 0.25
FIELD_Z0 = 7.28
FIELD_Z1 = 8.72
RIM_Z0 = 6.95
RIM_Z1 = 9.05

# UV rectangles in 0-16 space on the 64x64 atlas.
# Top-left 32x32 is the obverse, top-right is the reverse, and the strip
# under them is the reeded edge.
UV_OBVERSE = (0.0, 0.0, 8.0, 8.0)
UV_REVERSE = (8.0, 0.0, 16.0, 8.0)
UV_EDGE = (0.0, 8.0, 16.0, 10.0)


def put(px, x, y, color):
    if 0 <= x < ATLAS and 0 <= y < ATLAS:
        px[x, y] = color


def draw_disc_face(img: Image.Image, origin_x: int, origin_y: int, reverse: bool) -> None:
    """Draw one 32x32 coin face with a shaded rim and an embossed emblem."""
    px = img.load()
    cx = 15.5
    cy = 15.5
    radius = 15.2

    for y in range(FACE):
        for x in range(FACE):
            dx = x - cx
            dy = y - cy
            dist = math.hypot(dx, dy)
            if dist > radius:
                put(px, origin_x + x, origin_y + y, TRANSPARENT)
                continue

            # Lighting comes from the top-left, matching Minecraft item shading.
            light = (-dx - dy) / (radius * 1.6)
            if dist > 12.4:
                # Outer rim: bright lip, darker inner groove.
                if dist > 14.2:
                    color = RIM_HI if light > 0.15 else (RIM_LIGHT if light > -0.05 else RIM_MID)
                elif dist > 13.2:
                    color = RIM_LIGHT if light > 0.0 else RIM_MID
                else:
                    color = RIM_MID if light > 0.05 else RIM_DARK
                if dist > 14.7:
                    color = OUTLINE if light < 0.25 else RIM_DARK
            elif dist > 11.5:
                color = FIELD_DARK if light < 0.1 else RIM_DARK
            else:
                # Recessed field, slightly darker toward the bottom-right.
                if light > 0.18:
                    color = FIELD_LIGHT
                elif light > -0.08:
                    color = FIELD_MID
                else:
                    color = FIELD_DARK
            put(px, origin_x + x, origin_y + y, color)

    if reverse:
        draw_reverse_emblem(px, origin_x, origin_y)
    else:
        draw_obverse_emblem(px, origin_x, origin_y)


def stamp(px, ox, oy, cells, color):
    for x, y in cells:
        put(px, ox + x, oy + y, color)


def draw_obverse_emblem(px, ox: int, oy: int) -> None:
    """Crown over crossed hammers: the existing Coin of the Realm motif."""
    # Crown: three points, a band, and a darker base so it reads as embossed.
    crown = []
    for x in range(10, 22):
        crown.append((x, 11))
        crown.append((x, 12))
    crown.extend([
        (10, 9), (11, 9), (10, 10), (11, 10),
        (15, 8), (16, 8), (15, 9), (16, 9), (15, 10), (16, 10),
        (20, 9), (21, 9), (20, 10), (21, 10),
        (11, 13), (12, 13), (13, 13), (14, 13), (15, 13), (16, 13), (17, 13), (18, 13), (19, 13), (20, 13),
    ])
    stamp(px, ox, oy, crown, INK)
    stamp(px, ox, oy, [(11, 10), (15, 9), (16, 9), (20, 10), (12, 11), (19, 11)], CROWN_HI)
    stamp(px, ox, oy, [(10, 12), (21, 12), (12, 13), (19, 13)], INK_DEEP)
    stamp(px, ox, oy, [(11, 9), (16, 8), (20, 9)], RIM_HI)

    # Crossed hammers with thicker heads and handles.
    left_handle = [
        (12, 23), (13, 23), (13, 22), (13, 21), (14, 21), (14, 20), (14, 19),
        (15, 19), (15, 18), (15, 17), (16, 17),
    ]
    right_handle = [
        (19, 23), (18, 23), (18, 22), (18, 21), (17, 21), (17, 20), (17, 19),
        (16, 19), (16, 18), (16, 17),
    ]
    stamp(px, ox, oy, left_handle, HANDLE)
    stamp(px, ox, oy, right_handle, HANDLE)
    stamp(px, ox, oy, [(13, 22), (14, 20), (15, 18)], HANDLE_HI)
    stamp(px, ox, oy, [(18, 22), (17, 20), (16, 18)], HANDLE_HI)

    left_head = []
    right_head = []
    for x in range(9, 15):
        left_head.append((x, 15))
        left_head.append((x, 16))
    for x in range(10, 14):
        left_head.append((x, 17))
    for x in range(17, 23):
        right_head.append((x, 15))
        right_head.append((x, 16))
    for x in range(18, 22):
        right_head.append((x, 17))
    stamp(px, ox, oy, left_head, HEAD_DARK)
    stamp(px, ox, oy, right_head, HEAD_DARK)
    stamp(px, ox, oy, [(10, 15), (11, 15), (12, 15), (10, 16), (11, 16), (12, 16)], HEAD)
    stamp(px, ox, oy, [(19, 15), (20, 15), (21, 15), (19, 16), (20, 16), (21, 16)], HEAD)
    outline = [
        (8, 15), (8, 16), (9, 14), (14, 14), (15, 15), (14, 17), (13, 18), (9, 17),
        (23, 15), (23, 16), (22, 14), (17, 14), (16, 15), (17, 17), (18, 18), (22, 17),
        (11, 24), (20, 24),
    ]
    stamp(px, ox, oy, outline, INK_DEEP)


def draw_reverse_emblem(px, ox: int, oy: int) -> None:
    """Reverse: a ring of marks around a single royal pip, same gold language."""
    # Inner ring
    for y in range(FACE):
        for x in range(FACE):
            dist = math.hypot(x - 15.5, y - 15.5)
            if 9.2 <= dist <= 10.2:
                light = (-(x - 15.5) - (y - 15.5)) / 24.0
                put(px, ox + x, oy + y, RIM_LIGHT if light > 0 else FIELD_DARK)

    # Center pip / numeral mark that reads as a minted reverse.
    pip = [
        (15, 11), (16, 11),
        (14, 12), (15, 12), (16, 12), (17, 12),
        (15, 13), (16, 13),
        (15, 14), (16, 14),
        (15, 15), (16, 15),
        (15, 16), (16, 16),
        (15, 17), (16, 17),
        (14, 18), (15, 18), (16, 18), (17, 18),
        (13, 19), (14, 19), (15, 19), (16, 19), (17, 19), (18, 19),
    ]
    stamp(px, ox, oy, pip, INK)
    stamp(px, ox, oy, [(15, 12), (16, 13), (15, 14), (15, 15)], CROWN_HI)

    # Four small diamonds at the cardinal points, inside the ring.
    for x, y in ((15, 6), (16, 6), (15, 25), (16, 25), (6, 15), (6, 16), (25, 15), (25, 16)):
        put(px, ox + x, oy + y, INK)
    stamp(px, ox, oy, [(15, 7), (16, 24), (7, 16), (24, 15)], RIM_HI)


def draw_edge_strip(img: Image.Image) -> None:
    """Reeded edge: alternating light and dark gold so the rim reads as metal."""
    px = img.load()
    for y in range(32, 40):
        for x in range(ATLAS):
            reed = (x // 2) % 2 == 0
            band = y - 32
            if band in (0, 7):
                color = OUTLINE
            elif band in (1, 6):
                color = RIM_DARK if reed else RIM_MID
            elif reed:
                color = RIM_LIGHT if band in (2, 3) else RIM_MID
            else:
                color = RIM_MID if band in (2, 3) else RIM_DARK
            put(px, x, y, color)
    # Fill the unused atlas area with rim gold so a stray UV cannot show black.
    for y in range(40, ATLAS):
        for x in range(ATLAS):
            put(px, x, y, RIM_MID)


def build_atlas() -> Image.Image:
    img = Image.new("RGBA", (ATLAS, ATLAS), TRANSPARENT)
    draw_disc_face(img, 0, 0, reverse=False)
    draw_disc_face(img, 32, 0, reverse=True)
    draw_edge_strip(img)
    return img


def half_width(radius: float, y0: float, y1: float) -> float:
    """Largest half-width of a circle of `radius` across the slice [y0, y1]."""
    samples = [y0, y1]
    if y0 < CY < y1:
        samples.append(CY)
    best = 0.0
    for y in samples:
        dy = y - CY
        if abs(dy) < radius:
            best = max(best, math.sqrt(radius * radius - dy * dy))
    return best


def round4(value: float) -> float:
    return round(value, 4)


def face_uv(x0, y0, x1, y1, rect, flip_u=False):
    """Map a model XY rectangle onto a coin-face UV rectangle.

    Model Y grows upward; texture V grows downward, so the top of the face
    uses the smaller V. South faces flip U because that face is viewed from
    the opposite side.
    """
    u0, v0, u1, v1 = rect
    span = OUTER_R * 2.0

    def u_of(x):
        return u0 + ((x - (CX - OUTER_R)) / span) * (u1 - u0)

    def v_of(y):
        return v0 + (((CY + OUTER_R) - y) / span) * (v1 - v0)

    ua, ub = u_of(x0), u_of(x1)
    va, vb = v_of(y1), v_of(y0)
    if flip_u:
        ua, ub = ub, ua
    return [round4(ua), round4(va), round4(ub), round4(vb)]


def edge_uv_for_vertical(y0, y1):
    """UV for an up/down/east/west edge face, using the reeded strip."""
    u0, v0, u1, v1 = UV_EDGE
    # Wrap the reeding around the coin by using model Y as the U coordinate.
    span = OUTER_R * 2.0
    ua = u0 + ((y0 - (CY - OUTER_R)) / span) * (u1 - u0)
    ub = u0 + ((y1 - (CY - OUTER_R)) / span) * (u1 - u0)
    return [round4(ua), round4(v0), round4(ub), round4(v1)]


def closed_faces(x0, y0, z0, x1, y1, z1):
    """Every cuboid gets all six faces so the side view cannot show a hole.

    Minecraft's GUI camera looks at the south face when display rotation is
    zero, so the crown-and-hammers obverse is mapped onto     south. The reverse
    sits on north. Item frames use identity yaw so that same south face
    points out of the frame.
    """
    edge = edge_uv_for_vertical(y0, y1)
    # Side faces are thin in Z; give them the full edge-strip height.
    side = [round4(UV_EDGE[0]), round4(UV_EDGE[1]), round4(UV_EDGE[2]), round4(UV_EDGE[3])]
    return {
        "north": {"uv": face_uv(x0, y0, x1, y1, UV_REVERSE, flip_u=False), "texture": "#coin"},
        "south": {"uv": face_uv(x0, y0, x1, y1, UV_OBVERSE, flip_u=True), "texture": "#coin"},
        "east": {"uv": side, "texture": "#coin"},
        "west": {"uv": side, "texture": "#coin"},
        "up": {"uv": edge, "texture": "#coin"},
        "down": {"uv": edge, "texture": "#coin"},
    }


def add_box(elements, name, x0, y0, z0, x1, y1, z1):
    if x1 - x0 < 0.02 or y1 - y0 < 0.02 or z1 - z0 < 0.02:
        return
    elements.append(
        {
            "name": name,
            "from": [round4(x0), round4(y0), round4(z0)],
            "to": [round4(x1), round4(y1), round4(z1)],
            "faces": closed_faces(x0, y0, z0, x1, y1, z1),
        }
    )


def build_elements():
    """Slice the disc into field and rim boxes.

    The rim is thicker than the field, which reads as a raised lip. Field
    slices overlap the rim by a hair so the two rings cannot leave a gap.
    """
    elements = []
    y = CY - OUTER_R
    index = 0
    while y < CY + OUTER_R - 1e-6:
        y0 = y
        y1 = min(y + SLICE, CY + OUTER_R)
        outer = half_width(OUTER_R, y0, y1)
        inner = half_width(INNER_R, y0, y1)
        if outer <= 0.02:
            y = y1
            continue

        if inner <= 0.05:
            # Cap slices above and below the field are solid rim.
            add_box(
                elements,
                f"rim_cap_{index}",
                CX - outer,
                y0,
                RIM_Z0,
                CX + outer,
                y1,
                RIM_Z1,
            )
        else:
            # Overlap keeps the field tucked under the rim with no seam.
            overlap = 0.08
            add_box(
                elements,
                f"field_{index}",
                CX - inner - overlap,
                y0,
                FIELD_Z0,
                CX + inner + overlap,
                y1,
                FIELD_Z1,
            )
            add_box(
                elements,
                f"rim_left_{index}",
                CX - outer,
                y0,
                RIM_Z0,
                CX - inner,
                y1,
                RIM_Z1,
            )
            add_box(
                elements,
                f"rim_right_{index}",
                CX + inner,
                y0,
                RIM_Z0,
                CX + outer,
                y1,
                RIM_Z1,
            )
        index += 1
        y = y1
    return elements


def display_transforms():
    """Display transforms for every place the coin is drawn.

    GUI is a slight three-quarter view so the rim and thickness are visible
    while the crown and hammers stay readable. Hand transforms follow vanilla
    item conventions, scaled so the coin sits in the palm instead of filling
    the screen. Fixed (item frame) uses the vanilla 180-degree yaw so the
    obverse faces out of the frame.
    """
    return {
        "gui": {
            # Slight yaw and pitch so the inventory icon shows the rim and
            # thickness while the south-facing emblem stays readable.
            "rotation": [18, 28, 0],
            "translation": [0, 0.3, 0],
            "scale": [1.12, 1.12, 1.12],
        },
        "ground": {
            # Lay the coin nearly flat, the way a dropped coin sits.
            "rotation": [90, 0, 0],
            "translation": [0, 2.4, 0],
            "scale": [0.6, 0.6, 0.6],
        },
        "fixed": {
            # Identity yaw keeps the south-facing obverse pointed out of the
            # item frame. Generated sprites need 180 because their front faces
            # the other way; this 3D coin does not.
            "rotation": [0, 0, 0],
            "translation": [0, 0, 0],
            "scale": [1.2, 1.2, 1.2],
        },
        "head": {
            "rotation": [0, 180, 0],
            "translation": [0, 13.5, 7],
            "scale": [1.0, 1.0, 1.0],
        },
        "thirdperson_righthand": {
            # Turn the coin so the emblem, not the thin edge, faces outward.
            "rotation": [8, -38, 12],
            "translation": [0, 3.0, 1.0],
            "scale": [0.5, 0.5, 0.5],
        },
        "thirdperson_lefthand": {
            "rotation": [8, 38, -12],
            "translation": [0, 3.0, 1.0],
            "scale": [0.5, 0.5, 0.5],
        },
        "firstperson_righthand": {
            # Present the face toward the player, with a little roll so the
            # rim and thickness stay visible in the hand.
            "rotation": [12, -28, 18],
            "translation": [1.13, 3.2, 1.13],
            "scale": [0.7, 0.7, 0.7],
        },
        "firstperson_lefthand": {
            "rotation": [12, 28, -18],
            "translation": [1.13, 3.2, 1.13],
            "scale": [0.7, 0.7, 0.7],
        },
        "on_shelf": {
            "rotation": [0, 180, 0],
            "translation": [0, 0, 0],
            "scale": [1.0, 1.0, 1.0],
        },
    }


def build_model():
    return {
        "gui_light": "side",
        "ambientocclusion": False,
        "textures": {
            "coin": "cotr:item/coin",
            "particle": "cotr:item/coin",
        },
        "elements": build_elements(),
        "display": display_transforms(),
    }


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def write_model(path: Path, model: dict) -> None:
    """Write the coin model with each element kept compact.

    A fully expanded dump puts every coordinate on its own line and turns a
    128-element coin into thousands of lines. Compact elements stay readable
    in review while remaining valid Minecraft JSON.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["{"]
    lines.append('  "gui_light": "side",')
    lines.append('  "ambientocclusion": false,')
    lines.append('  "textures": {')
    lines.append('    "coin": "cotr:item/coin",')
    lines.append('    "particle": "cotr:item/coin"')
    lines.append("  },")
    lines.append('  "elements": [')
    elements = model["elements"]
    for i, element in enumerate(elements):
        comma = "," if i < len(elements) - 1 else ""
        lines.append("    " + json.dumps(element, separators=(",", ":")) + comma)
    lines.append("  ],")
    lines.append('  "display": ' + json.dumps(model["display"], indent=2).replace("\n", "\n  "))
    lines.append("}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_pack_files(atlas: Image.Image) -> None:
    texture_path = PACK_DIR / "assets/cotr/textures/item/coin.png"
    texture_path.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(texture_path, format="PNG")

    write_json(
        PACK_DIR / "pack.mcmeta",
        {
            "pack": {
                "description": "Coin of the Realm Resource Pack",
                "min_format": RESOURCE_MIN_FORMAT,
                "max_format": RESOURCE_MAX_FORMAT,
            }
        },
    )
    write_json(
        PACK_DIR / "assets/cotr/items/coin.json",
        {"model": {"type": "minecraft:model", "model": "cotr:item/coin"}},
    )
    write_model(PACK_DIR / "assets/cotr/models/item/coin.json", build_model())

    readme = PACK_DIR / "assets/cotr/textures/item/README.txt"
    readme.write_text(
        "\n".join(
            [
                "Coin of the Realm texture atlas",
                "===============================",
                "",
                "coin.png is a 64x64 atlas used by the 3D coin model:",
                "- Top-left 32x32: obverse (crown over crossed hammers)",
                "- Top-right 32x32: reverse (mint mark and ring)",
                "- Strip at y=32..39: reeded edge",
                "",
                "The plugin has one gold denomination, so this atlas is the",
                "complete coin design. Rebuild it with:",
                "  python3 tools/build_coin_assets.py",
                "",
                "Preview images are written to build/coin-previews.",
                "",
                "The item model key stays cotr:coin, which loads",
                "assets/cotr/items/coin.json. Existing coins keep that key.",
                "",
            ]
        ),
        encoding="utf-8",
    )


def rebuild_zip() -> str:
    """Write a deterministic zip so the SHA-1 in config.yml stays stable."""
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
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
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            arcname = path.relative_to(PACK_DIR).as_posix()
            info = zipfile.ZipInfo(arcname)
            info.date_time = (2026, 9, 15, 0, 0, 0)
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, path.read_bytes())
    digest = hashlib.sha1(ZIP_PATH.read_bytes()).hexdigest()
    return digest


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


def validate_pack() -> None:
    """Fail if the pack is missing files, textures, or closed faces."""
    meta = json.loads((PACK_DIR / "pack.mcmeta").read_text(encoding="utf-8"))
    pack = meta["pack"]
    if pack.get("min_format") != RESOURCE_MIN_FORMAT or pack.get("max_format") != RESOURCE_MAX_FORMAT:
        raise SystemExit(f"unexpected pack format: {pack}")

    item_def = json.loads((PACK_DIR / "assets/cotr/items/coin.json").read_text(encoding="utf-8"))
    model_id = item_def["model"]["model"]
    if model_id != "cotr:item/coin":
        raise SystemExit(f"item definition points at {model_id}")

    model = json.loads((PACK_DIR / "assets/cotr/models/item/coin.json").read_text(encoding="utf-8"))
    texture_rel = model["textures"]["coin"].split(":", 1)[1]
    texture_path = PACK_DIR / "assets/cotr/textures" / f"{texture_rel}.png"
    if not texture_path.is_file():
        raise SystemExit(f"missing texture {texture_path}")

    atlas = Image.open(texture_path)
    if atlas.size != (ATLAS, ATLAS):
        raise SystemExit(f"atlas size {atlas.size}, expected {(ATLAS, ATLAS)}")

    required_faces = {"north", "south", "east", "west", "up", "down"}
    if not model["elements"]:
        raise SystemExit("model has no elements")
    for element in model["elements"]:
        missing = required_faces - set(element["faces"])
        if missing:
            raise SystemExit(f"{element.get('name')} missing faces {missing}")
        for face_name, face in element["faces"].items():
            uv = face["uv"]
            if any(v < -0.001 or v > 16.001 for v in uv):
                raise SystemExit(f"{element.get('name')} {face_name} uv out of range: {uv}")
            if face["texture"] != "#coin":
                raise SystemExit("face texture must be #coin")
        for key in ("from", "to"):
            if any(v < -16 or v > 32 for v in element[key]):
                raise SystemExit(f"{element.get('name')} {key} out of model bounds")

    for slot in ("gui", "ground", "fixed", "firstperson_righthand", "thirdperson_righthand"):
        if slot not in model["display"]:
            raise SystemExit(f"missing display transform {slot}")

    with zipfile.ZipFile(ZIP_PATH) as zf:
        names = set(zf.namelist())
    needed = {
        "pack.mcmeta",
        "assets/cotr/items/coin.json",
        "assets/cotr/models/item/coin.json",
        "assets/cotr/textures/item/coin.png",
        "assets/cotr/items/coin_bag.json",
        "assets/cotr/items/coin_purse.json",
        "assets/cotr/models/item/coin_bag.json",
        "assets/cotr/models/item/coin_purse.json",
        "assets/cotr/models/item/coin_purse_partial.json",
        "assets/cotr/models/item/coin_purse_full.json",
        "assets/cotr/textures/item/coin_bag.png",
        "assets/cotr/textures/item/coin_purse.png",
        "assets/cotr/textures/item/coin_purse_partial.png",
        "assets/cotr/textures/item/coin_purse_full.png",
    }
    missing = needed - names
    if missing:
        raise SystemExit(f"zip missing {missing}")
    print(f"validated pack: {len(model['elements'])} elements, zip ok")


# --- Preview renderer -------------------------------------------------------
# A small software renderer is enough to check silhouette, thickness, and UVs
# without launching the Minecraft client.


def rotate_xyz(point, rotation):
    x, y, z = point
    rx, ry, rz = [math.radians(a) for a in rotation]
    # Minecraft display rotation order is X, then Y, then Z.
    cy, sy = math.cos(rx), math.sin(rx)
    y, z = y * cy - z * sy, y * sy + z * cy
    cy, sy = math.cos(ry), math.sin(ry)
    x, z = x * cy + z * sy, -x * sy + z * cy
    cy, sy = math.cos(rz), math.sin(rz)
    x, y = x * cy - y * sy, x * sy + y * cy
    return x, y, z


def transform_point(point, display):
    x, y, z = point
    # Display translation is applied before rotation, in model units / 16.
    tx, ty, tz = display.get("translation", [0, 0, 0])
    sx, sy, sz = display.get("scale", [1, 1, 1])
    x = (x - 8.0) * sx + tx
    y = (y - 8.0) * sy + ty
    z = (z - 8.0) * sz + tz
    return rotate_xyz((x, y, z), display.get("rotation", [0, 0, 0]))


FACE_VERTS = {
    "north": lambda f, t: [(f[0], f[1], f[2]), (t[0], f[1], f[2]), (t[0], t[1], f[2]), (f[0], t[1], f[2])],
    "south": lambda f, t: [(t[0], f[1], t[2]), (f[0], f[1], t[2]), (f[0], t[1], t[2]), (t[0], t[1], t[2])],
    "west": lambda f, t: [(f[0], f[1], t[2]), (f[0], f[1], f[2]), (f[0], t[1], f[2]), (f[0], t[1], t[2])],
    "east": lambda f, t: [(t[0], f[1], f[2]), (t[0], f[1], t[2]), (t[0], t[1], t[2]), (t[0], t[1], f[2])],
    "down": lambda f, t: [(f[0], f[1], t[2]), (t[0], f[1], t[2]), (t[0], f[1], f[2]), (f[0], f[1], f[2])],
    "up": lambda f, t: [(f[0], t[1], f[2]), (t[0], t[1], f[2]), (t[0], t[1], t[2]), (f[0], t[1], t[2])],
}

FACE_NORMAL = {
    "north": (0, 0, -1),
    "south": (0, 0, 1),
    "west": (-1, 0, 0),
    "east": (1, 0, 0),
    "down": (0, -1, 0),
    "up": (0, 1, 0),
}


def sample_atlas(atlas, u, v):
    w, h = atlas.size
    x = min(w - 1, max(0, int(u / 16.0 * w)))
    y = min(h - 1, max(0, int(v / 16.0 * h)))
    return atlas.getpixel((x, y))


def render_view(model, atlas, display, size=256, bg=(36, 32, 28, 255), perspective=False):
    img = Image.new("RGBA", (size, size), bg)
    px = img.load()
    depth = [[-1e9 for _ in range(size)] for _ in range(size)]

    quads = []
    for element in model["elements"]:
        f = element["from"]
        t = element["to"]
        for face_name, face in element["faces"].items():
            verts = [transform_point(p, display) for p in FACE_VERTS[face_name](f, t)]
            normal = rotate_xyz(FACE_NORMAL[face_name], display.get("rotation", [0, 0, 0]))
            quads.append((verts, face["uv"], normal))

    # Orthographic camera looking toward +Z after the display transform, which
    # matches a face-on GUI view when rotation is zero. For hand views the
    # display rotation already turns the coin toward the camera.
    light = rotate_xyz((-0.4, 0.7, -0.6), [0, 0, 0])
    light_len = math.sqrt(sum(c * c for c in light))
    light = tuple(c / light_len for c in light)

    for verts, uv, normal in quads:
        shade = 0.55 + 0.45 * max(0.0, normal[0] * light[0] + normal[1] * light[1] + normal[2] * light[2])
        projected = []
        for x, y, z in verts:
            if perspective:
                cam_z = z + 18.0
                if cam_z <= 0.2:
                    cam_z = 0.2
                scale = 14.0 / cam_z
                sx = size * 0.5 + x * scale * (size / 18.0)
                sy = size * 0.52 - y * scale * (size / 18.0)
            else:
                scale = size / 18.0
                sx = size * 0.5 + x * scale
                sy = size * 0.5 - y * scale
            projected.append((sx, sy, z))

        u0, v0, u1, v1 = uv
        uv_corners = [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]
        raster_quad(px, depth, size, projected, uv_corners, atlas, shade)

    return img


def raster_quad(px, depth, size, projected, uv_corners, atlas, shade):
    # Split the quad into two triangles.
    for tri in ((0, 1, 2), (0, 2, 3)):
        raster_tri(
            px,
            depth,
            size,
            [projected[i] for i in tri],
            [uv_corners[i] for i in tri],
            atlas,
            shade,
        )


def raster_tri(px, depth, size, pts, uvs, atlas, shade):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    min_x = max(0, int(math.floor(min(xs))))
    max_x = min(size - 1, int(math.ceil(max(xs))))
    min_y = max(0, int(math.floor(min(ys))))
    max_y = min(size - 1, int(math.ceil(max(ys))))
    (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = pts
    denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
    if abs(denom) < 1e-8:
        return
    for y in range(min_y, max_y + 1):
        for x in range(min_x, max_x + 1):
            w0 = ((y1 - y2) * (x - x2) + (x2 - x1) * (y - y2)) / denom
            w1 = ((y2 - y0) * (x - x2) + (x0 - x2) * (y - y2)) / denom
            w2 = 1.0 - w0 - w1
            if w0 < -0.01 or w1 < -0.01 or w2 < -0.01:
                continue
            z = w0 * z0 + w1 * z1 + w2 * z2
            if z < depth[y][x]:
                continue
            u = w0 * uvs[0][0] + w1 * uvs[1][0] + w2 * uvs[2][0]
            v = w0 * uvs[0][1] + w1 * uvs[1][1] + w2 * uvs[2][1]
            color = sample_atlas(atlas, u, v)
            if color[3] < 16:
                continue
            depth[y][x] = z
            px[x, y] = (
                min(255, int(color[0] * shade)),
                min(255, int(color[1] * shade)),
                min(255, int(color[2] * shade)),
                255,
            )


def label(img: Image.Image, text: str) -> Image.Image:
    canvas = Image.new("RGBA", (img.width, img.height + 28), (24, 22, 20, 255))
    canvas.paste(img, (0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.text((8, img.height + 6), text, fill=(236, 220, 180, 255))
    return canvas


def render_previews(model, atlas) -> None:
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    display = model["display"]
    views = {
        "coin-gui.png": (display["gui"], False, "GUI icon"),
        "coin-face.png": (
            {"rotation": [0, 0, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]},
            False,
            "Obverse",
        ),
        "coin-side.png": (
            {"rotation": [0, 90, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]},
            False,
            "Side view",
        ),
        "coin-hand.png": (
            {
                "rotation": display["firstperson_righthand"]["rotation"],
                "translation": [0, 0, 0],
                "scale": [1, 1, 1],
            },
            True,
            "In-hand angle",
        ),
        "coin-frame.png": (display["fixed"], False, "Item frame"),
        "coin-ground.png": (
            {"rotation": [58, 24, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]},
            False,
            "Ground",
        ),
    }
    tiles = []
    for name, (display, perspective, title) in views.items():
        rendered = render_view(model, atlas, display, size=280, perspective=perspective)
        labeled = label(rendered, title)
        labeled.save(PREVIEW_DIR / name)
        tiles.append(labeled)
        print(f"wrote {PREVIEW_DIR / name}")

    sheet = Image.new("RGBA", (280 * 3, (280 + 28) * 2), (24, 22, 20, 255))
    for i, tile in enumerate(tiles[:6]):
        sheet.paste(tile, ((i % 3) * 280, (i // 3) * (280 + 28)))
    sheet.save(PREVIEW_DIR / "coin-preview-sheet.png")
    atlas.resize((256, 256), Image.NEAREST).save(PREVIEW_DIR / "coin-atlas.png")
    print(f"wrote {PREVIEW_DIR / 'coin-preview-sheet.png'}")
    copy_previews_to_artifacts()


def copy_previews_to_artifacts() -> None:
    """Copy previews into the agent artifact directory when it is available."""
    try:
        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        return
    if not ARTIFACT_DIR.is_dir():
        return
    for path in PREVIEW_DIR.glob("*.png"):
        target = ARTIFACT_DIR / path.name
        target.write_bytes(path.read_bytes())
        print(f"copied {target}")


def update_datapack_meta() -> None:
    path = ROOT / "src/main/resources/cotr-datapack/pack.mcmeta"
    write_json(
        path,
        {
            "pack": {
                "description": "Coin of the Realm Data Pack",
                "min_format": DATA_MIN_FORMAT,
                "max_format": DATA_MAX_FORMAT,
            }
        },
    )


def main() -> None:
    atlas = build_atlas()
    write_pack_files(atlas)
    update_datapack_meta()
    digest = rebuild_zip()
    update_config_hash(digest)
    validate_pack()
    model = json.loads((PACK_DIR / "assets/cotr/models/item/coin.json").read_text(encoding="utf-8"))
    render_previews(model, atlas)
    print(f"resource pack sha1 {digest}")


if __name__ == "__main__":
    main()
