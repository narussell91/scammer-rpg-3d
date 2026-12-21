"""Compare a fresh capture with the stored baseline. Needs Pillow.

    python3 tests/les_pipeline/compare_captures.py NEW_DIR [--threshold 1.0]

Reports the share of pixels that moved by more than 24/255 in any channel.
It flags change. It does not say whether the change is good.
"""

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageChops

BASE = Path(__file__).resolve().parents[2] / "docs/les-pipeline/baseline"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("new", type=Path)
    ap.add_argument("--baseline", type=Path, default=BASE)
    ap.add_argument("--threshold", type=float, default=1.0, help="percent of pixels")
    args = ap.parse_args()
    failed = 0
    names = sorted(p.name for p in args.baseline.glob("*.png"))
    if not names:
        sys.exit(f"no baseline images in {args.baseline}")
    for name in names:
        if not (args.new / name).exists():
            print(f"FAIL {name}: not captured")
            failed += 1
            continue
        a, b = (Image.open(d / name).convert("RGB") for d in (args.baseline, args.new))
        if a.size != b.size:
            print(f"FAIL {name}: size {b.size}, baseline {a.size}")
            failed += 1
            continue
        r, g, bl = ImageChops.difference(a, b).split()
        peak = ImageChops.lighter(ImageChops.lighter(r, g), bl)
        share = 100 * sum(peak.histogram()[25:]) / (a.width * a.height)
        bad = share > args.threshold
        failed += bad
        print(f"{'FAIL' if bad else 'PASS'} {name}: {share:.3f}% of pixels changed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
