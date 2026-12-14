#!/usr/bin/env python3
"""ساخت tileهای خوانا از بروشور (همان چیزی که با آن کل PDF خوانده شد).

استفاده:
    python3 rescue/scripts/render_tiles.py --out /tmp/najat
    python3 rescue/scripts/render_tiles.py --out /tmp/najat --scale 4 --columns
    python3 rescue/scripts/render_tiles.py --out /tmp/najat --crop 900 200 1400 700 --scale 5

قواعد (از docs/03):
  * رندر فقط با PDFium (pypdfium2) — pymupdf گلیف را تخریب می‌کند.
  * مبدأ مختصات این اسکریپت **بالا-چپ** است (مثل تصویر)، نه پایین-چپ PDF.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PDF = ROOT.parent / "google_drive" / "wjoo683k9ICZdYBge29Rv1cdrQGFIBXW8Y5mJnn1 (1).pdf"

# هندسهٔ استخراج‌شده از get_drawings() — نه حدس
COLUMN_CENTERS_PT = [412, 633, 854, 1075, 1296]
COLUMN_WIDTH_PT = 221
GRID_TOP_PT = 240
GRID_BOTTOM_PT = 2290
ROW_COUNT = 12


def get_page(pdf_path: Path, page_no: int, scale: float):
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(str(pdf_path))
    page = doc[page_no]
    w, h = page.get_size()
    img = page.render(scale=scale).to_pil().convert("RGB")
    return img, w, h


def crop(img, x0, y0, x1, y1, scale: float, out: Path):
    box = (int(x0 * scale), int(y0 * scale), int(x1 * scale), int(y1 * scale))
    img.crop(box).save(out)
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", nargs="?", default=str(DEFAULT_PDF))
    ap.add_argument("--out", default="/tmp/rescue-tiles")
    ap.add_argument("--scale", type=float, default=3.0)
    ap.add_argument("--page", type=int, default=2, help="۱ یا ۲ (پیش‌فرض ۲ = نقشهٔ راه)")
    ap.add_argument("--crop", nargs=4, type=float, metavar=("X0", "Y0", "X1", "Y1"))
    ap.add_argument("--columns", action="store_true", help="۵ نوار ستون درس")
    ap.add_argument("--rows", action="store_true", help="۱۲ نوار ردیف مرحله")
    ap.add_argument("--side", action="store_true", help="نوار ۱۲ مرحله + نوار درصد + فوتر")
    args = ap.parse_args()

    pdf_path = Path(args.pdf)
    if not pdf_path.exists():
        print(f"FAIL: {pdf_path} پیدا نشد")
        return 2
    try:
        import pypdfium2  # noqa: F401
    except ImportError:
        print("FAIL: pypdfium2 نصب نیست — pip install pypdfium2 pillow")
        return 2

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    page = args.page - 1
    img, w, h = get_page(pdf_path, page, args.scale)
    print(f"رندر: صفحهٔ {args.page} · {w:.0f}×{h:.0f} pt · scale={args.scale} · {img.width}×{img.height}px")

    made = []
    if args.crop:
        p = out_dir / "crop.png"
        made.append(crop(img, *args.crop, args.scale, p))
    else:
        made.append(crop(img, 0, 0, w, h, args.scale, out_dir / "overview.png"))

        if args.columns:
            half = COLUMN_WIDTH_PT / 2
            band_h = (GRID_BOTTOM_PT - GRID_TOP_PT) / 2
            for i, cx in enumerate(COLUMN_CENTERS_PT):
                for part in (0, 1):
                    y0 = GRID_TOP_PT + part * band_h
                    p = out_dir / f"col{i + 1}_{'top' if part == 0 else 'bottom'}.png"
                    made.append(crop(img, cx - half - 40, y0, cx + half + 40, y0 + band_h + 20, args.scale, p))

        if args.rows:
            step = (GRID_BOTTOM_PT - GRID_TOP_PT) / ROW_COUNT
            for r in range(ROW_COUNT):
                y0 = GRID_TOP_PT + r * step
                p = out_dir / f"row{r + 1:02d}.png"
                made.append(crop(img, 240, y0, 1420, y0 + step + 10, args.scale, p))

        if args.side:
            made.append(crop(img, 1455, 330, 1790, 2687, args.scale, out_dir / "side_stages.png"))
            made.append(crop(img, 0, 2200, 300, 2687, args.scale, out_dir / "side_mastery.png"))
            made.append(crop(img, 0, 2280, 1830, 2687, args.scale, out_dir / "footer.png"))

    for p in made:
        print(f"  ✅ {p}")
    print(f"\n{len(made)} تصویر در {out_dir} ساخته شد.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
