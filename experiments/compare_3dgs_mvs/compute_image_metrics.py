"""Compute PSNR, SSIM and optional LPIPS between rendered and ground-truth images.

The script matches images by filename stem. For example, `renders/0001.png` is
matched with `gt/0001.jpg` or `gt/0001.png`.

Dependencies:
    pip install numpy pillow scikit-image
Optional LPIPS:
    pip install torch lpips
"""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

import numpy as np
from PIL import Image

try:
    from skimage.metrics import structural_similarity
except Exception:  # pragma: no cover - dependency fallback
    structural_similarity = None

try:
    import lpips
    import torch
except Exception:  # pragma: no cover - optional dependency
    lpips = None
    torch = None


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pred", required=True, type=Path, help="Directory of rendered images.")
    parser.add_argument("--gt", required=True, type=Path, help="Directory of ground-truth test images.")
    parser.add_argument("--out", required=True, type=Path, help="Output CSV path.")
    parser.add_argument("--lpips", action="store_true", help="Compute LPIPS if torch/lpips are installed.")
    return parser.parse_args()


def load_rgb(path: Path) -> np.ndarray:
    with Image.open(path) as img:
        return np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0


def resize_to_match(pred: np.ndarray, gt: np.ndarray) -> np.ndarray:
    if pred.shape == gt.shape:
        return pred
    h, w = gt.shape[:2]
    pred_img = Image.fromarray(np.clip(pred * 255.0, 0, 255).astype(np.uint8))
    pred_img = pred_img.resize((w, h), Image.Resampling.BICUBIC)
    return np.asarray(pred_img, dtype=np.float32) / 255.0


def psnr(pred: np.ndarray, gt: np.ndarray) -> float:
    mse = float(np.mean((pred - gt) ** 2))
    if mse == 0:
        return float("inf")
    return 20.0 * math.log10(1.0 / math.sqrt(mse))


def ssim(pred: np.ndarray, gt: np.ndarray) -> float | None:
    if structural_similarity is None:
        return None
    return float(structural_similarity(gt, pred, channel_axis=2, data_range=1.0))


def to_lpips_tensor(image: np.ndarray):
    tensor = torch.from_numpy(image).permute(2, 0, 1).unsqueeze(0)
    return tensor * 2.0 - 1.0


def collect_images(directory: Path) -> dict[str, Path]:
    return {
        p.stem: p
        for p in sorted(directory.iterdir())
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    }


def fmt(value: float | None) -> str:
    if value is None:
        return ""
    if math.isinf(value):
        return "inf"
    return f"{value:.6f}"


def main() -> None:
    args = parse_args()
    pred_images = collect_images(args.pred)
    gt_images = collect_images(args.gt)

    common = sorted(set(pred_images) & set(gt_images))
    if not common:
        raise SystemExit("No matching image stems found between --pred and --gt.")

    lpips_model = None
    if args.lpips:
        if lpips is None or torch is None:
            print("LPIPS requested but torch/lpips is not installed; LPIPS column will be empty.")
        else:
            lpips_model = lpips.LPIPS(net="alex")
            lpips_model.eval()

    rows: list[dict[str, str]] = []
    psnr_values: list[float] = []
    ssim_values: list[float] = []
    lpips_values: list[float] = []

    for stem in common:
        pred = load_rgb(pred_images[stem])
        gt = load_rgb(gt_images[stem])
        pred = resize_to_match(pred, gt)

        psnr_value = psnr(pred, gt)
        ssim_value = ssim(pred, gt)
        lpips_value = None

        if lpips_model is not None:
            with torch.no_grad():
                lpips_value = float(lpips_model(to_lpips_tensor(pred), to_lpips_tensor(gt)).item())

        psnr_values.append(psnr_value)
        if ssim_value is not None:
            ssim_values.append(ssim_value)
        if lpips_value is not None:
            lpips_values.append(lpips_value)

        rows.append({
            "image": stem,
            "psnr": fmt(psnr_value),
            "ssim": fmt(ssim_value),
            "lpips": fmt(lpips_value),
        })

    rows.append({
        "image": "AVERAGE",
        "psnr": fmt(float(np.mean(psnr_values))),
        "ssim": fmt(float(np.mean(ssim_values)) if ssim_values else None),
        "lpips": fmt(float(np.mean(lpips_values)) if lpips_values else None),
    })

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["image", "psnr", "ssim", "lpips"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"Matched images: {len(common)}")
    print(f"Wrote: {args.out}")


if __name__ == "__main__":
    main()
