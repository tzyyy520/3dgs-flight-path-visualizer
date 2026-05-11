"""Split UAV images into train/test folders for the comparison experiment.

Example:
    python split_dataset.py --images /data/uav/images --output /data/split --interval 8 --copy
"""

from __future__ import annotations

import argparse
import csv
import shutil
from pathlib import Path


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--images", required=True, type=Path, help="Directory containing original UAV images.")
    parser.add_argument("--output", required=True, type=Path, help="Output directory for train/test split.")
    parser.add_argument("--interval", default=8, type=int, help="Every Nth image is assigned to test.")
    parser.add_argument("--copy", action="store_true", help="Copy files instead of creating a CSV manifest only.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.interval < 2:
        raise SystemExit("--interval must be at least 2")
    if not args.images.exists():
        raise SystemExit(f"Image directory not found: {args.images}")

    images = sorted(p for p in args.images.iterdir() if p.suffix.lower() in IMAGE_EXTS and p.is_file())
    if not images:
        raise SystemExit(f"No images found in: {args.images}")

    args.output.mkdir(parents=True, exist_ok=True)
    train_dir = args.output / "train"
    test_dir = args.output / "test"
    if args.copy:
        train_dir.mkdir(exist_ok=True)
        test_dir.mkdir(exist_ok=True)

    manifest_path = args.output / "split_manifest.csv"
    with manifest_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["index", "filename", "split"])
        writer.writeheader()
        for idx, image_path in enumerate(images):
            split = "test" if idx % args.interval == 0 else "train"
            writer.writerow({"index": idx, "filename": image_path.name, "split": split})
            if args.copy:
                dst = (test_dir if split == "test" else train_dir) / image_path.name
                shutil.copy2(image_path, dst)

    train_count = sum(1 for idx, _ in enumerate(images) if idx % args.interval != 0)
    test_count = len(images) - train_count
    print(f"Images: {len(images)}")
    print(f"Train: {train_count}")
    print(f"Test: {test_count}")
    print(f"Manifest: {manifest_path}")


if __name__ == "__main__":
    main()
