"""Original repeating sRGB textures. No photographs, no baked sunlight.

Brick courses are 0.075 m and brick widths are 0.22 m. A 256 px tile covers
2.0 m, which is 128 px/m. UVs are position_in_meters / 2.0, so the pattern
does not stretch when a wall gets longer. Ground grain is low amplitude.
The street shader repeats asphalt every 6 m and concrete every 4 m.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "assets" / "textures" / "environment"
BRICK_PPM = 128
BRICK_SIZE = 256  # 2.0 m
GROUND_SIZE = 256


def _clamp(value: float) -> int:
    return max(0, min(255, int(round(value))))


def _shift(color, delta):
    return tuple(_clamp(channel + delta) for channel in color)


def brick_image(base: tuple[int, int, int], mortar: tuple[int, int, int], seed: int) -> Image.Image:
    rng = random.Random(seed)
    image = Image.new("RGB", (BRICK_SIZE, BRICK_SIZE))
    pixels = image.load()
    brick_w = 0.22 * BRICK_PPM
    brick_h = 0.075 * BRICK_PPM
    mortar_px = 0.012 * BRICK_PPM
    # One tint per brick, looked up by row/column, so the grain is the
    # masonry unit and not high-frequency speckle.
    tints: dict[tuple[int, int], float] = {}
    for y in range(BRICK_SIZE):
        row = int(y / brick_h)
        stagger = (brick_w * 0.5) if row % 2 else 0.0
        row_pos = y % brick_h
        for x in range(BRICK_SIZE):
            col = int((x + stagger) / brick_w)
            col_pos = (x + stagger) % brick_w
            on_mortar = row_pos < mortar_px or col_pos < mortar_px
            if on_mortar:
                pixels[x, y] = mortar
                continue
            key = (row, col)
            if key not in tints:
                tints[key] = rng.uniform(-16, 14)
            pixels[x, y] = _shift(base, tints[key])
    return image


def grain_image(
    size: int,
    base: tuple[int, int, int],
    seed: int,
    seams: float | None,
    amplitude: float = 10.0,
    seam_strength: float = 18.0,
    sine: float = 3.0,
) -> Image.Image:
    rng = random.Random(seed)
    # Low-frequency field, then a slight per-pixel wobble. Avoids stripes.
    field = [[rng.uniform(-1, 1) for _ in range(32)] for _ in range(32)]
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    for y in range(size):
        fy = y / size * 31
        y0 = int(fy)
        y1 = min(31, y0 + 1)
        ty = fy - y0
        for x in range(size):
            fx = x / size * 31
            x0 = int(fx)
            x1 = min(31, x0 + 1)
            tx = fx - x0
            noise = (
                field[y0][x0] * (1 - tx) * (1 - ty)
                + field[y0][x1] * tx * (1 - ty)
                + field[y1][x0] * (1 - tx) * ty
                + field[y1][x1] * tx * ty
            )
            delta = noise * amplitude + math.sin(x * 0.05 + y * 0.04) * sine
            if seams:
                mx = x % seams
                my = y % seams
                if mx < 2 or my < 2:
                    delta -= seam_strength
            pixels[x, y] = _shift(base, delta)
    return image


def flat_image(color: tuple[int, int, int], size: int = 64) -> Image.Image:
    return Image.new("RGB", (size, size), color)


LIBRARY = {
    "brick_red": ("brick", (122, 52, 34), (78, 72, 64), 11),
    "brick_brown": ("brick", (98, 58, 42), (74, 68, 60), 19),
    "brick_buff": ("brick", (168, 150, 122), (96, 90, 80), 23),
    "brick_dark": ("brick", (78, 42, 36), (58, 54, 50), 29),
    "stone": ("grain", (138, 126, 108), 31, None),
    "asphalt": ("grain", (54, 54, 52), 41, None),
    "concrete": ("grain", (158, 150, 136), 47, 96),
    "lot": ("grain", (132, 126, 114), 67, None),
    "roof": ("grain", (42, 42, 40), 53, None),
    "iron": ("grain", (28, 30, 32), 59, None),
    "door": ("grain", (62, 40, 28), 61, None),
    "glass": ("flat", (52, 74, 86)),
    "shop_green": ("flat", (46, 78, 58)),
    "shop_burgundy": ("flat", (110, 48, 54)),
    "shop_navy": ("flat", (42, 58, 82)),
    "shop_black": ("flat", (48, 48, 52)),
    "shop_cream": ("flat", (176, 160, 128)),
    "brass": ("flat", (120, 92, 48)),
}


def material_specs() -> dict:
    """glTF material settings keyed by the same names as the PNGs."""
    specs = {}
    for name in LIBRARY:
        roughness = 0.92
        double = False
        if name == "glass":
            roughness = 0.4
            double = True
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


def write_textures(directory: Path | None = None) -> dict[str, bytes]:
    directory = directory or OUT
    directory.mkdir(parents=True, exist_ok=True)
    images: dict[str, bytes] = {}
    for name, spec in LIBRARY.items():
        kind = spec[0]
        if kind == "brick":
            image = brick_image(spec[1], spec[2], spec[3])
        elif kind == "grain":
            size = GROUND_SIZE if name in {"asphalt", "concrete", "lot"} else 128 if name in {"stone", "roof", "iron", "door"} else 64
            # Asphalt and lot stay low-contrast. Concrete keeps a slab seam, quieter than M02.
            if name == "asphalt":
                image = grain_image(size, spec[1], spec[2], spec[3], amplitude=4.0, seam_strength=0.0, sine=0.0)
            elif name == "concrete":
                image = grain_image(size, spec[1], spec[2], spec[3], amplitude=5.0, seam_strength=9.0, sine=1.2)
            elif name == "lot":
                image = grain_image(size, spec[1], spec[2], spec[3], amplitude=4.0, seam_strength=0.0, sine=0.0)
            else:
                image = grain_image(size, spec[1], spec[2], spec[3])
        else:
            image = flat_image(spec[1])
        target = directory / f"{name}.png"
        image.save(target, "PNG")
        images[name] = target.read_bytes()
    return images


if __name__ == "__main__":
    written = write_textures()
    print(f"wrote {len(written)} textures to {OUT}")
