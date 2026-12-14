"""Original repeating sRGB textures. No photographs, no baked sunlight.

Brick UVs are position_in_meters / 2.0, so a tile is exactly 2.0 m.
Courses are 2.0/28 = 0.0714 m and the brick module is 2.0/9 = 0.222 m
(face about 0.210 m, mortar about 0.012 m). Sidewalk flags are 1.524 m
(5 ft) and the concrete tile covers two of them. Asphalt covers 8 m.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "assets" / "textures" / "environment"
BRICK_PX = 512
BRICK_M = 2.0


def _clamp(value: float) -> int:
    return max(0, min(255, int(round(value))))


def _rgb(color) -> tuple[int, int, int]:
    return tuple(_clamp(channel) for channel in color)


def _mix(a, b, t: float):
    return tuple(a[i] * (1.0 - t) + b[i] * t for i in range(3))


def _hash(ix: int, iy: int, seed: int) -> float:
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return (n & 0xFFFFFF) / float(0xFFFFFF)


def brick_image(base: tuple[int, int, int], mortar: tuple[int, int, int], seed: int) -> Image.Image:
    """Seamless 2 m tile. Color comes from the continuous meter coordinate."""
    image = Image.new("RGB", (BRICK_PX, BRICK_PX))
    pixels = image.load()
    course = BRICK_M / 28.0
    module = BRICK_M / 9.0
    mortar_m = 0.012
    for y in range(BRICK_PX):
        my = (y + 0.5) / BRICK_PX * BRICK_M
        row = math.floor(my / course)
        in_course = my - row * course
        stagger = module * 0.5 if row % 2 else 0.0
        for x in range(BRICK_PX):
            mx = (x + 0.5) / BRICK_PX * BRICK_M
            shifted = mx + stagger
            col = math.floor(shifted / module)
            in_brick = shifted - col * module
            on_mortar = in_course < mortar_m or in_brick < mortar_m
            if on_mortar:
                joint = min(in_course, in_brick) / mortar_m
                shade = 0.78 + 0.22 * joint
                pixels[x, y] = _rgb(_mix(mortar, _mix(mortar, base, 0.25), 1.0 - shade * 0.35))
                continue
            h = _hash(col, row, seed)
            tint = (h - 0.5) * 22.0
            if h > 0.94:
                tint -= 18.0
            elif h < 0.04:
                tint += 14.0
            edge_x = min(in_brick - mortar_m, module - in_brick) / (module * 0.5)
            edge_y = min(in_course - mortar_m, course - in_course) / (course * 0.5)
            edge = min(1.0, edge_x * 3.0, edge_y * 3.0)
            face = _mix(base, _mix(base, (base[0] + 18, base[1] + 8, base[2] + 4), 0.5), 0.15 * (1.0 - edge))
            # A few bricks carry a soft vertical soot streak, not per-pixel speckle.
            if h > 0.82:
                streak = 0.5 + 0.5 * math.sin((in_brick / module) * math.pi)
                tint -= 8.0 * streak
            pixels[x, y] = _rgb(tuple(channel + tint * edge for channel in face))
    return image.filter(ImageFilter.SMOOTH)


def sidewalk_image() -> Image.Image:
    """Two 1.524 m flags. Joints are the slab edges, not an indoor grid."""
    size = 512
    tile_m = 3.048
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    rng = random.Random(47)
    stains = [(rng.uniform(0.15, 0.85), rng.uniform(0.15, 0.85), rng.uniform(0.04, 0.12)) for _ in range(7)]
    base = (154, 148, 138)
    joint = (96, 92, 84)
    for y in range(size):
        my = (y + 0.5) / size * tile_m
        for x in range(size):
            mx = (x + 0.5) / size * tile_m
            fx = mx % 1.524
            fy = my % 1.524
            on_joint = fx < 0.012 or fy < 0.012 or fx > 1.512 or fy > 1.512
            slab = _hash(int(mx / 1.524), int(my / 1.524), 47)
            color = _mix(base, (base[0] + 10, base[1] + 8, base[2] + 6), (slab - 0.5) * 0.8 + 0.5)
            grain = (_hash(x // 3, y // 3, 9) - 0.5) * 8.0
            color = tuple(channel + grain for channel in color)
            for sx, sy, rad in stains:
                d = math.hypot(mx / tile_m - sx, my / tile_m - sy)
                if d < rad:
                    color = _mix(color, (118, 112, 102), (1.0 - d / rad) * 0.45)
            if on_joint:
                color = joint
            pixels[x, y] = _rgb(color)
    return image


def asphalt_image() -> Image.Image:
    size = 512
    tile_m = 8.0
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    base = (65, 68, 73)
    rng = random.Random(41)
    stones = [(rng.randrange(size), rng.randrange(size), rng.choice((-10, -6, 8, 12))) for _ in range(700)]
    for y in range(size):
        for x in range(size):
            u = x / size
            v = y / size
            patch = 8.0 if 0.22 < u < 0.46 and 0.18 < v < 0.40 else 0.0
            crack = abs(v - (0.62 + 0.04 * math.sin(u * 18.0) + 0.02 * math.sin(u * 40.0)))
            delta = patch
            if crack < 0.004:
                delta -= 22.0
            oil = math.hypot(u - 0.7, v - 0.3)
            if oil < 0.12:
                delta -= (1.0 - oil / 0.12) * 14.0
            pixels[x, y] = _rgb(tuple(channel + delta for channel in base))
    pix = image.load()
    for sx, sy, shift in stones:
        r, g, b = pix[sx, sy]
        pix[sx, sy] = _rgb((r + shift, g + shift, b + shift * 0.8))
    return image.filter(ImageFilter.SMOOTH_MORE)


def macro_image() -> Image.Image:
    """Low-frequency wear. 0.5 gray is neutral. Sampled over ~18 m."""
    size = 128
    rng = random.Random(88)
    field = [[rng.uniform(0.35, 0.72) for _ in range(16)] for _ in range(16)]
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    for y in range(size):
        fy = y / size * 15
        y0 = int(fy)
        y1 = min(15, y0 + 1)
        ty = fy - y0
        for x in range(size):
            fx = x / size * 15
            x0 = int(fx)
            x1 = min(15, x0 + 1)
            tx = fx - x0
            noise = (
                field[y0][x0] * (1 - tx) * (1 - ty)
                + field[y0][x1] * tx * (1 - ty)
                + field[y1][x0] * (1 - tx) * ty
                + field[y1][x1] * tx * ty
            )
            value = int(noise * 255)
            pixels[x, y] = (value, value, value)
    return image.filter(ImageFilter.GaussianBlur(radius=1.2))


def limestone_image() -> Image.Image:
    size = 256
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    base = (168, 156, 132)
    joint = (120, 112, 98)
    block_w = size / 2
    block_h = size / 4
    for y in range(size):
        row = int(y / block_h)
        stagger = (block_w * 0.5) if row % 2 else 0.0
        for x in range(size):
            sx = (x + stagger) % size
            on = (y % block_h) < 3 or (sx % block_w) < 3
            h = _hash(int((x + stagger) / block_w), row, 31)
            color = joint if on else tuple(channel + (h - 0.5) * 16 for channel in base)
            pixels[x, y] = _rgb(color)
    return image


def iron_image() -> Image.Image:
    size = 128
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    paint = (44, 58, 50)
    rust = (92, 58, 40)
    for y in range(size):
        for x in range(size):
            h = _hash(x // 4, y // 4, 59)
            color = paint
            if h > 0.93 and (x + y) % 7 < 3:
                color = rust
            edge = 0 if x < 3 or y < 3 else 6
            pixels[x, y] = _rgb(tuple(channel - edge for channel in color))
    return image


def curb_image() -> Image.Image:
    """Light stone curb, darker gutter along one edge. Tile is 2 m along the street."""
    size = 256
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    stone = (176, 168, 152)
    gutter = (78, 76, 72)
    for y in range(size):
        for x in range(size):
            band = y / size
            if band < 0.22:
                color = gutter
            elif band < 0.30:
                color = _mix(gutter, stone, (band - 0.22) / 0.08)
            else:
                grain = (_hash(x // 2, y // 2, 12) - 0.5) * 10
                color = tuple(channel + grain for channel in stone)
            pixels[x, y] = _rgb(color)
    return image


def flat_image(color: tuple[int, int, int], size: int = 64) -> Image.Image:
    return Image.new("RGB", (size, size), color)


def roof_image() -> Image.Image:
    size = 128
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    base = (62, 60, 56)
    for y in range(size):
        for x in range(size):
            seam = 14 if (x % 32) < 2 else 0
            grain = (_hash(x // 2, y // 2, 53) - 0.5) * 8
            pixels[x, y] = _rgb(tuple(channel - seam + grain for channel in base))
    return image


LIBRARY = {
    "brick_red": ("brick", (150, 92, 72), (124, 112, 100), 11),
    "brick_brown": ("brick", (118, 74, 56), (110, 100, 90), 19),
    "brick_buff": ("brick", (176, 158, 128), (132, 122, 108), 23),
    "brick_dark": ("brick", (96, 62, 52), (108, 98, 90), 29),
    "stone": ("limestone",),
    "asphalt": ("asphalt",),
    "concrete": ("sidewalk",),
    "lot": ("lot",),
    "roof": ("roof",),
    "iron": ("iron",),
    "door": ("door",),
    "glass": ("flat", (46, 62, 74)),
    "shop_green": ("flat", (46, 78, 58)),
    "shop_burgundy": ("flat", (110, 48, 54)),
    "shop_navy": ("flat", (42, 58, 82)),
    "shop_black": ("flat", (36, 36, 38)),
    "shop_cream": ("flat", (176, 160, 128)),
    "brass": ("flat", (120, 92, 48)),
    "curb": ("curb",),
    "macro": ("macro",),
}


def material_specs() -> dict:
    """glTF material settings keyed by the same names as the PNGs."""
    specs = {}
    for name in LIBRARY:
        roughness = 0.92
        double = False
        if name == "glass":
            roughness = 0.45
            double = False
        elif name == "iron":
            roughness = 0.72
            double = True
        elif name.startswith("shop_") or name == "brass":
            roughness = 0.84
            double = True
        elif name == "door":
            roughness = 0.8
        specs[name] = {"texture": name, "roughness": roughness, "double_sided": double, "metallic": 0.0}
    return specs


def _lot_image() -> Image.Image:
    size = 256
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    base = (124, 118, 106)
    for y in range(size):
        for x in range(size):
            grain = (_hash(x // 4, y // 4, 67) - 0.5) * 12
            pixels[x, y] = _rgb(tuple(channel + grain for channel in base))
    return image


def _door_image() -> Image.Image:
    size = 128
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    base = (74, 48, 36)
    for y in range(size):
        for x in range(size):
            rail = 18 if y % 32 < 3 else 0
            grain = (_hash(x // 3, y // 8, 61) - 0.5) * 10
            pixels[x, y] = _rgb(tuple(channel - rail + grain for channel in base))
    return image


def write_textures(directory: Path | None = None) -> dict[str, bytes]:
    directory = directory or OUT
    directory.mkdir(parents=True, exist_ok=True)
    images: dict[str, bytes] = {}
    for name, spec in LIBRARY.items():
        kind = spec[0]
        if kind == "brick":
            image = brick_image(spec[1], spec[2], spec[3])
        elif kind == "sidewalk":
            image = sidewalk_image()
        elif kind == "asphalt":
            image = asphalt_image()
        elif kind == "macro":
            image = macro_image()
        elif kind == "limestone":
            image = limestone_image()
        elif kind == "iron":
            image = iron_image()
        elif kind == "curb":
            image = curb_image()
        elif kind == "roof":
            image = roof_image()
        elif kind == "lot":
            image = _lot_image()
        elif kind == "door":
            image = _door_image()
        else:
            image = flat_image(spec[1])
        target = directory / f"{name}.png"
        image.save(target, "PNG")
        images[name] = target.read_bytes()
    return images


if __name__ == "__main__":
    written = write_textures()
    print(f"wrote {len(written)} textures to {OUT}")
