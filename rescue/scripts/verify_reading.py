#!/usr/bin/env python3
"""اثبات ماشینیِ اینکه PDF چتر نجات لایهٔ متن ندارد و ابعادش همان چیزی است که ادعا شد.

اجرا:
    python3 rescue/scripts/verify_reading.py [path/to/file.pdf]

اگر pypdfium2 نبود، با pymupdf هم تلاش می‌کند (ولی هشدار می‌دهد که رندرر معتبر نیست).
خروجی کد ۰ = ادعاهای فایل docs/01 تأیید شد.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT.parent / "google_drive" / "wjoo683k9ICZdYBge29Rv1cdrQGFIBXW8Y5mJnn1 (1).pdf"

EXPECTED = {
    "pages": 2,
    "width_pt": 1899.212646484375,
    "height_pt": 2686.028076171875,
    "text_layer_chars": 0,
}


def open_pdf(path: Path):
    try:
        import pypdfium2 as pdfium  # noqa: F401
        return "pdfium"
    except ImportError:
        pass
    try:
        import fitz  # noqa: F401
        return "pymupdf"
    except ImportError:
        raise SystemExit("نه pypdfium2 و نه pymupdf نصب نیست. pip install pypdfium2")


def main(argv: list[str]) -> int:
    path = Path(argv[1]) if len(argv) > 1 else DEFAULT
    if not path.exists():
        print(f"FAIL: فایل پیدا نشد: {path}")
        return 2

    engine = open_pdf(path)
    report: dict = {"file": str(path), "engine": engine, "checks": []}

    if engine == "pdfium":
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(str(path))
        n = len(doc)
        w, h = doc[0].get_size()
        chars = sum(len(doc[i].get_textpage().get_text_range()) for i in range(n))
        drawings = [sum(1 for _ in doc[i].get_objects()) for i in range(n)]
    else:
        import fitz
        doc = fitz.open(str(path))
        n = len(doc)
        w, h = doc[0].rect.width, doc[0].rect.height
        chars = sum(len(doc[i].get_text()) for i in range(n))
        drawings = [len(doc[i].get_drawings()) for i in range(n)]

    def check(name, got, want, ok=None):
        ok = (got == want) if ok is None else ok
        report["checks"].append({"name": name, "got": got, "expected": want, "ok": bool(ok)})
        print(f"{'✅' if ok else '❌'} {name}: got={got!r} expected={want!r}")
        return ok

    all_ok = True
    all_ok &= check("تعداد صفحه", n, EXPECTED["pages"])
    all_ok &= check("عرض صفحه (pt)", round(w, 3), round(EXPECTED["width_pt"], 3))
    all_ok &= check("ارتفاع صفحه (pt)", round(h, 3), round(EXPECTED["height_pt"], 3))
    all_ok &= check("مجموع کاراکتر لایهٔ متن", chars, EXPECTED["text_layer_chars"])
    all_ok &= check(
        "صفحه ۲ پر از گرافیک برداری است (متن به منحنی تبدیل شده)",
        drawings[1], None, ok=drawings[1] > 500,
    )
    if engine == "pymupdf":
        print("⚠️  با pymupdf اجرا شد؛ رندرر معتبر برای خواندن تصویری PDFium است (docs/03 · B2).")

    report["ok"] = bool(all_ok)
    report["conclusion"] = (
        "PDF لایهٔ متن ندارد؛ هر خواندن باید تصویری باشد."
        if chars == 0
        else "لایهٔ متن وجود دارد؛ بازبینی تصویری اختیاری است."
    )
    print("\n" + report["conclusion"])
    print("PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
