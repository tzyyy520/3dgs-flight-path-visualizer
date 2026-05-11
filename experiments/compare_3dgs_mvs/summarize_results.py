"""Convert experiment CSV results into a Markdown table for the thesis."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


FIELDS = [
    "method",
    "psnr",
    "ssim",
    "lpips",
    "fps",
    "load_time_s",
    "model_size_mb",
    "notes",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path, help="Input CSV path.")
    parser.add_argument("--out", required=True, type=Path, help="Output Markdown path.")
    return parser.parse_args()


def cell(row: dict[str, str], field: str) -> str:
    value = row.get(field, "").strip()
    return value if value else "-"


def main() -> None:
    args = parse_args()
    with args.input.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    missing = [field for field in FIELDS if field not in (rows[0].keys() if rows else [])]
    if missing:
        raise SystemExit(f"Missing columns: {', '.join(missing)}")

    lines = [
        "| 方法 | PSNR ↑ | SSIM ↑ | LPIPS ↓ | FPS ↑ | 加载时间/s ↓ | 模型大小/MB ↓ | 说明 |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append(
            "| "
            + " | ".join([
                cell(row, "method"),
                cell(row, "psnr"),
                cell(row, "ssim"),
                cell(row, "lpips"),
                cell(row, "fps"),
                cell(row, "load_time_s"),
                cell(row, "model_size_mb"),
                cell(row, "notes"),
            ])
            + " |"
        )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote: {args.out}")


if __name__ == "__main__":
    main()
