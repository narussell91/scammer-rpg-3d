#!/usr/bin/env python3
"""M04-QA screenshot diagnostics. Requires Python 3.9+, Pillow, numpy.

Image sets ("SET" arguments) can be:
  * a capture directory written by tests/visual/capture.gd (contains capture.json)
  * ref:<name>  -- reference images named in the pose manifest's
                   reference_images (e.g. ref:m03_integrated, ref:m03_i0)

Commands:
  check   SET [--manifest M] --out DIR
          Validates one set: missing images, dimensions, all-black / flat
          frames, repeated hashes across poses, suspicious sky-coloured floor.
  compare A B [--manifest M] --out DIR [--threshold 24] [--only id,id]
          Matches poses BY ID ONLY, runs `check` on both sides, and writes
          side-by-side sheets (A | B | diff heatmap), an overview contact sheet,
          and changed-pixel fractions.

Every number here is a DIAGNOSTIC, not an artistic quality score. A large
changed fraction means "look here", not "worse". Images from different
GPUs/drivers/renderers are not pixel-comparable; the report says so when the
capture metadata differs.
Exit code: 0 ok, 1 when any image is missing/invalid (warnings do not fail).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO / "tests/visual/poses/m03_poses.json"
EXPECTED_SIZE = (1280, 720)

# Heuristic thresholds (documented in docs/qa/m04/DIAGNOSTICS.md).
BLACK_MEAN = 8.0          # mean luminance below this -> all-black warning
FLAT_STD = 4.0            # per-channel std below this -> flat-frame warning
SKY_TOP_ROWS = 0.12       # fraction of rows used to sample the sky colour
SKY_MIN_TOP_FRACTION = 0.25  # need this much sky-like top area to trust the sample
SKY_FLOOR_ROWS = 0.30     # bottom fraction of rows treated as "floor region"
SKY_COLOR_TOL = 18.0      # RGB distance to the sampled sky colour
SKY_FLOOR_WARN = 0.03     # warn if this fraction of the floor region matches sky


def res_path(p: str) -> Path:
    return REPO / p[len("res://"):] if p.startswith("res://") else Path(p)


def load_manifest(path: Path) -> dict:
    return json.loads(path.read_text())


def load_set(spec: str, manifest: dict) -> dict:
    """Returns {"name", "meta", "images": {pose_id: Path|None}}."""
    if spec.startswith("ref:"):
        key = spec[4:]
        imgs = {}
        for p in manifest["poses"]:
            ref = p.get("reference_images", {}).get(key)
            if ref:
                imgs[p["id"]] = res_path(ref)
        return {"name": spec, "meta": {"source": f"pose manifest reference_images[{key}]",
                                       "note": manifest.get("note", "")}, "images": imgs}
    d = Path(spec)
    meta_file = d / "capture.json"
    if not meta_file.exists():
        raise SystemExit(f"{spec}: no capture.json (not a capture directory)")
    meta = json.loads(meta_file.read_text())
    imgs = {rec["id"]: d / rec["file"] for rec in meta.get("images", [])}
    slim = {k: meta.get(k) for k in ("label", "commit", "status", "engine", "display_server", "os",
                                       "renderer", "adapter", "adapter_api", "project_render_settings")}
    return {"name": meta.get("label") or d.name, "meta": slim, "images": imgs,
            "repeat": {r["id"]: r.get("repeat_identical") for r in meta.get("images", [])}}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rgb(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB"), dtype=np.uint8)


def sky_floor_check(a: np.ndarray) -> dict:
    """Warns when the floor region contains many pixels of the sampled sky colour.
    Heuristic only: blue cars, signage, glass and wet-looking surfaces trigger it,
    and a view without visible sky cannot be checked."""
    h = a.shape[0]
    top = a[: max(1, int(h * SKY_TOP_ROWS))].reshape(-1, 3).astype(np.float32)
    r, g, b = top[:, 0], top[:, 1], top[:, 2]
    sky_like = (b > r + 8) & (b >= g - 4) & ((r + g + b) / 3 > 90)
    frac_top = float(sky_like.mean())
    if frac_top < SKY_MIN_TOP_FRACTION:
        return {"checked": False, "reason": f"sky not visible in top rows ({frac_top:.2f})"}
    sky = np.median(top[sky_like], axis=0)
    floor = a[int(h * (1 - SKY_FLOOR_ROWS)):].reshape(-1, 3).astype(np.float32)
    dist = np.linalg.norm(floor - sky, axis=1)
    frac = float((dist < SKY_COLOR_TOL).mean())
    return {"checked": True, "sky_rgb": [round(float(x)) for x in sky], "floor_sky_fraction": round(frac, 4),
            "warn": frac > SKY_FLOOR_WARN}


def check_set(s: dict, pose_ids: list[str]) -> dict:
    out = {"set": s["name"], "meta": s["meta"], "images": {}, "errors": [], "warnings": []}
    hashes: dict[str, list[str]] = {}
    for pid in pose_ids:
        path = s["images"].get(pid)
        rec: dict = {"path": str(path) if path else None}
        out["images"][pid] = rec
        if path is None or not path.exists():
            rec["status"] = "MISSING"
            out["errors"].append(f"{pid}: missing image")
            continue
        try:
            a = read_rgb(path)
        except Exception as e:  # noqa: BLE001
            rec["status"] = "UNREADABLE"
            out["errors"].append(f"{pid}: unreadable ({e})")
            continue
        h, w = a.shape[:2]
        rec.update(width=w, height=h, sha256=sha256(path))
        hashes.setdefault(rec["sha256"], []).append(pid)
        lum = a.astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
        rec["mean_luma"] = round(float(lum.mean()), 2)
        rec["channel_std"] = [round(float(x), 2) for x in a.reshape(-1, 3).std(axis=0)]
        flags = []
        if (w, h) != EXPECTED_SIZE:
            flags.append(f"invalid dimensions {w}x{h} (expected {EXPECTED_SIZE[0]}x{EXPECTED_SIZE[1]})")
            out["errors"].append(f"{pid}: {flags[-1]}")
        if rec["mean_luma"] < BLACK_MEAN:
            flags.append("all-black frame")
        elif max(rec["channel_std"]) < FLAT_STD:
            flags.append("flat frame (near-uniform colour)")
        sky = sky_floor_check(a)
        rec["sky_floor"] = sky
        if sky.get("warn"):
            flags.append(f"sky-coloured pixels in floor region ({sky['floor_sky_fraction']:.1%}); possible void")
        if s.get("repeat", {}).get(pid) is False:
            flags.append("repeat capture of the same pose produced a different image (non-deterministic)")
        rec["warnings"] = flags
        rec["status"] = "OK" if not flags else "WARN"
        for f in flags:
            if not f.startswith("invalid dimensions"):
                out["warnings"].append(f"{pid}: {f}")
    for hsh, ids in hashes.items():
        if len(ids) > 1:
            out["warnings"].append(f"repeated frame hash across poses {ids} (stale or identical frames)")
            for pid in ids:
                out["images"][pid].setdefault("warnings", []).append(f"identical to {[i for i in ids if i != pid]}")
                out["images"][pid]["status"] = "WARN"
    return out


def label_bar(img: Image.Image, text: str) -> Image.Image:
    bar = Image.new("RGB", (img.width, 22), (20, 20, 24))
    ImageDraw.Draw(bar).text((6, 5), text, fill=(235, 235, 235))
    out = Image.new("RGB", (img.width, img.height + 22))
    out.paste(bar, (0, 0))
    out.paste(img, (0, 22))
    return out


def heatmap(diff: np.ndarray) -> Image.Image:
    d = np.clip(diff.astype(np.float32) * 3.0, 0, 255).astype(np.uint8)
    rgb = np.stack([d, (d * 0.35).astype(np.uint8), (255 - d) // 6], axis=-1)
    return Image.fromarray(rgb)


def compare_pair(a_path: Path, b_path: Path, threshold: int) -> tuple[dict, Image.Image | None]:
    a, b = read_rgb(a_path), read_rgb(b_path)
    if a.shape != b.shape:
        return {"comparable": False, "reason": f"size mismatch {a.shape[1]}x{a.shape[0]} vs {b.shape[1]}x{b.shape[0]}"}, None
    diff = np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2)
    stats = {
        "comparable": True,
        "threshold": threshold,
        "changed_fraction": round(float((diff > threshold).mean()), 5),
        "mean_abs_diff": round(float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean()), 3),
        "max_diff": int(diff.max()),
        "identical": bool(diff.max() == 0),
    }
    return stats, heatmap(diff)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("set")
    cmp_ = sub.add_parser("compare")
    cmp_.add_argument("a")
    cmp_.add_argument("b")
    cmp_.add_argument("--threshold", type=int, default=24, help="per-pixel max channel difference counted as changed")
    cmp_.add_argument("--thumb", type=int, default=640, help="width of each panel in side-by-side sheets")
    for p in (c, cmp_):
        p.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
        p.add_argument("--out", required=True)
        p.add_argument("--only", default="")
    ns = ap.parse_args()
    manifest = load_manifest(Path(ns.manifest))
    only = [x for x in ns.only.split(",") if x]
    out = Path(ns.out)
    out.mkdir(parents=True, exist_ok=True)

    if ns.cmd == "check":
        s = load_set(ns.set, manifest)
        ids = [i for i in s["images"] if not only or i in only]
        rep = check_set(s, ids)
        (out / "check.json").write_text(json.dumps(rep, indent=2))
        print(f"[check] {s['name']}: {len(ids)} images, {len(rep['errors'])} errors, {len(rep['warnings'])} warnings")
        for w in rep["errors"] + rep["warnings"]:
            print("  -", w)
        return 1 if rep["errors"] else 0

    A, B = load_set(ns.a, manifest), load_set(ns.b, manifest)
    matched = [p["id"] for p in manifest["poses"] if p["id"] in A["images"] and p["id"] in B["images"]]
    if only:
        matched = [i for i in matched if i in only]
    only_a = sorted(set(A["images"]) - set(B["images"]))
    only_b = sorted(set(B["images"]) - set(A["images"]))
    ca, cb = check_set(A, matched), check_set(B, matched)
    env_keys = ("renderer", "adapter", "os", "engine")
    env_a = {k: A["meta"].get(k) for k in env_keys}
    env_b = {k: B["meta"].get(k) for k in env_keys}
    env_match = all(env_a[k] == env_b[k] and env_a[k] is not None for k in env_keys)
    pairs = {}
    sheets_dir = out / "sheets"
    sheets_dir.mkdir(exist_ok=True)
    overview = []
    for pid in matched:
        pa, pb = A["images"][pid], B["images"][pid]
        if ca["images"][pid]["status"] in ("MISSING", "UNREADABLE") or cb["images"][pid]["status"] in ("MISSING", "UNREADABLE"):
            pairs[pid] = {"comparable": False, "reason": "missing or unreadable image"}
            continue
        stats, hm = compare_pair(pa, pb, ns.threshold)
        pairs[pid] = stats
        tw = ns.thumb
        def thumb(img: Image.Image) -> Image.Image:
            return img.resize((tw, int(img.height * tw / img.width)), Image.Resampling.LANCZOS)
        ia, ib = Image.open(pa).convert("RGB"), Image.open(pb).convert("RGB")
        panels = [label_bar(thumb(ia), f"A {A['name']}"), label_bar(thumb(ib), f"B {B['name']}")]
        if hm is not None:
            panels.append(label_bar(thumb(hm), f"diff >{ns.threshold}: {stats['changed_fraction']:.2%} (diagnostic)"))
        sheet = Image.new("RGB", (sum(p.width for p in panels), max(p.height for p in panels) + 24), (12, 12, 14))
        x = 0
        for p in panels:
            sheet.paste(p, (x, 24))
            x += p.width
        ImageDraw.Draw(sheet).text((6, 6), f"{pid}", fill=(255, 200, 90))
        sp = sheets_dir / f"{pid}.png"
        sheet.save(sp)
        pairs[pid]["sheet"] = str(sp.relative_to(out))
        overview.append((pid, sheet))
    # Overview contact sheet: every matched pose, scaled down, in manifest order.
    if overview:
        w = 960
        rows = [s.resize((w, int(s.height * w / s.width)), Image.Resampling.LANCZOS) for _, s in overview]
        cs = Image.new("RGB", (w, sum(r.height for r in rows)), (0, 0, 0))
        y = 0
        for r in rows:
            cs.paste(r, (0, y))
            y += r.height
        cs.save(out / "contact_sheet.png")
    rep = {
        "tool": "tests/visual/compare.py",
        "disclaimer": "Changed-pixel fractions are diagnostics, not artistic quality scores.",
        "a": A["name"], "b": B["name"], "a_meta": A["meta"], "b_meta": B["meta"],
        "environment_match": env_match,
        "environment_note": None if env_match else
            "Capture environments differ (renderer/adapter/OS/engine) or are unknown for a reference set: pixel differences include driver/GPU rasterisation differences and are not attributable to content changes.",
        "matched": matched, "only_in_a": only_a, "only_in_b": only_b,
        "threshold": ns.threshold, "pairs": pairs,
        "check_a": ca, "check_b": cb,
    }
    (out / "compare.json").write_text(json.dumps(rep, indent=2))
    md = [f"# Visual comparison: {A['name']} vs {B['name']}", "",
          "Changed-pixel fractions are **diagnostics, not artistic quality scores**.", "",
          f"Environment match: **{env_match}**" + ("" if env_match else f" — {rep['environment_note']}"), "",
          f"Matched poses: {len(matched)}; only in A: {only_a or 'none'}; only in B: {only_b or 'none'}", "",
          f"| pose | changed (> {ns.threshold}) | mean abs diff | A warnings | B warnings |", "|---|---|---|---|---|"]
    for pid in matched:
        s = pairs[pid]
        ch = f"{s['changed_fraction']:.2%}" if s.get("comparable") else f"n/a ({s.get('reason')})"
        md_a = "; ".join(ca["images"][pid].get("warnings", [])) or "-"
        md_b = "; ".join(cb["images"][pid].get("warnings", [])) or "-"
        md.append(f"| {pid} | {ch} | {s.get('mean_abs_diff', '-')} | {md_a} | {md_b} |")
    md += ["", "Errors:", *(f"- {e}" for e in ca["errors"] + cb["errors"])] if ca["errors"] or cb["errors"] else []
    (out / "REPORT.md").write_text("\n".join(md) + "\n")
    print(f"[compare] {A['name']} vs {B['name']}: {len(matched)} matched, env_match={env_match}, "
          f"errors A={len(ca['errors'])} B={len(cb['errors'])}, warnings A={len(ca['warnings'])} B={len(cb['warnings'])} -> {out}")
    return 1 if ca["errors"] or cb["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
