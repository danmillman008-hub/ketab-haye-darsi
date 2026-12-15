"""کنترل فایل‌های Wordِ ساخته‌شده در برابر دادهٔ برنامه.

دو چیز را می‌سنجد:

  W1  هر باکسِ `program.json` باید **عیناً** در متن همان `.docx` آمده باشد
      (متن ورد ترتیبِ منطقی دارد؛ استخراج متنِ PDF با bidi جابه‌جا می‌شود،
      پس سنجش روی خودِ فایل ورد انجام می‌شود).
  W2  شمار برگِ هر `.pdf` باید با شمارِ ثبت‌شده در `out/manifest.json` برابر
      باشد (آزمونِ ۲ هفته‌ای = ۴ برگ).

اجرا:  _scratch/venv/bin/python rescue/scripts/check_word.py
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

import pymupdf
from docx import Document

ROOT = Path(__file__).resolve().parents[1]
RESULTS = []


def check(cid, title, ok, detail=""):
    RESULTS.append(dict(id=cid, title=title, ok=bool(ok), detail=str(detail)))
    return bool(ok)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("\u200c", "").replace("ي", "ی").replace("ك", "ک")
    return re.sub(r"\s+", "", s)


def docx_text(path: Path) -> str:
    d = Document(path)
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            for cell in row.cells:
                parts += [p.text for p in cell.paragraphs]
                for it in cell.tables:
                    for r2 in it.rows:
                        for c2 in r2.cells:
                            parts += [p.text for p in c2.paragraphs]
    return norm(" ".join(parts))


def main() -> int:
    prog = json.loads((ROOT / "data" / "program.json").read_text(encoding="utf-8"))
    man = json.loads((ROOT / "out" / "manifest.json").read_text(encoding="utf-8"))
    by_label = {p["label"]: p for p in prog["programs"]}

    # ---------- W1: متن باکس‌ها عیناً در ورد هست
    total, miss = 0, []
    for entry in man:
        path = ROOT / entry["path"]
        if not path.exists():
            miss.append((entry["label"], "-", "فایل ورد نیست", entry["path"]))
            continue
        text = docx_text(path)
        item = by_label[entry["label"]]
        for day in item["days"]:
            for b in day["boxes"]:
                for key in ("subject", "topic", "detail"):
                    total += 1
                    needle = norm(b[key])
                    if needle and needle not in text:
                        miss.append((entry["label"], day["name"], key, b[key]))
    check("W1", f"هر {total} رشتهٔ درس/موضوع/دستورِ مطالعه عیناً در فایل ورد هست",
          not miss,
          (f"{len(miss)} رشته پیدا نشد:\n" + "\n".join(
              f"  {a} | {b} | {c} | {d[:80]}" for a, b, c, d in miss[:10]))
          if miss else "همه عیناً آمده‌اند")

    # ---------- W2: شمار برگ PDF
    wrong, seen, missing_pdf = [], 0, []
    for entry in man:
        pdf = (ROOT / entry["path"]).with_suffix(".pdf")
        if not pdf.exists():
            missing_pdf.append(entry["label"])
            continue
        seen += 1
        n = pymupdf.open(pdf).page_count
        if n != entry["pages"]:
            wrong.append(f"{entry['label']}: {n} ≠ {entry['pages']}")
    check("W2", "شمار برگِ هر PDF با برنامه برابر است",
          not wrong and not missing_pdf,
          ("; ".join(wrong + [f"PDF ندارد: {x}" for x in missing_pdf])
           if (wrong or missing_pdf) else f"{seen} فایل PDF، همگی درست"))

    # ---------- W3: تعداد فایل‌ها = تعداد آزمون‌ها
    check("W3", "به‌ازای هر آزمون یک docx و یک pdf هست",
          len(man) == len(prog["programs"]) == 17,
          f"manifest={len(man)} · program={len(prog['programs'])} · "
          f"docx={sum(1 for e in man if (ROOT / e['path']).exists())} · "
          f"pdf={sum(1 for e in man if (ROOT / e['path']).with_suffix('.pdf').exists())}")

    # ---------- W4: شکل مسیر مطابق ریپو
    bad_path = [e["path"] for e in man
                if not re.match(r"^برنامه تحصیلی/(تاریخ اعلام‌نشده/|۰[۰-۹]|۱[۰-۲])",
                                e["path"])]
    check("W4", "مسیر فایل‌ها شکل ریپو را دارد (پوشهٔ ماه + پوشهٔ تاریخ)",
          not bad_path, bad_path or "۱۷ مسیر همگی استاندارد")

    # ---------- گزارش
    fails = [r for r in RESULTS if not r["ok"]]
    print()
    for r in RESULTS:
        print(f"  [{'PASS' if r['ok'] else 'FAIL'}] {r['id']:<3} {r['title']}")
        if r["detail"]:
            for line in str(r["detail"]).split("\n")[:12]:
                print(f"           {line}")
    print(f"\n  {len(RESULTS) - len(fails)}/{len(RESULTS)} کنترل فایل پاس شد")

    lines = ["# گزارش کنترل فایل‌های Word و PDF", "",
             f"**{len(RESULTS) - len(fails)}/{len(RESULTS)} پاس**", "",
             "| # | کنترل | نتیجه | جزئیات |", "|---|---|---|---|"]
    for r in RESULTS:
        d = str(r["detail"]).replace("|", "\\|").replace("\n", "<br>")[:700]
        lines.append(f"| {r['id']} | {r['title']} | "
                     f"{'✅ پاس' if r['ok'] else '❌ شکست'} | {d} |")
    (ROOT / "docs" / "09-word-file-report.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    print("  گزارش: rescue/docs/09-word-file-report.md")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
