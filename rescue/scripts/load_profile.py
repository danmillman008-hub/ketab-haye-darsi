#!/usr/bin/env python3
"""محاسبهٔ بار صفحه‌ای هر مرحله از ماتریس — قابل بازبینی، نه دستی.

انگیزه: در تحلیل مقایسه‌ای (docs/04) لازم بود بدانیم هر ردیف ماتریس چند
صفحهٔ درس است. دو دام واقعی سر راه بود:

1. آرایهٔ `chapters` و `grades` مجموعه‌ای (set) بودند، نه نقشهٔ متناظر.
   ضرب دکارتی‌شان ۲۹ سلول از ۴۴ سلول را غلط می‌کرد. حالا
   `chapters_by_grade` مرجع است.
2. ستون فیزیک بازه‌های «تا ابتدای …» دارد. اگر کل فصل شمرده شود، ردیف ۴
   می‌شود ۱۶۴ صفحه به‌جای ۱۲۶. پس `phys_subrange` صریح است.

اجرا:  python3 rescue/scripts/load_profile.py
خروجی: جدول متنی + rescue/data/load-profile.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "data" / "curriculum-reference.json"
MATRIX = ROOT / "data" / "curriculum-matrix.json"
OUT = ROOT / "data" / "load-profile.json"

COLS = {"زیست‌شناسی": "bio", "ریاضی": "math", "فیزیک": "phys", "شیمی": "chem"}

# بازه‌های جزئی فیزیک، خوانده‌شده از متن پوستر («تا ابتدای …»).
# کلید: (ردیف, پایه, فصل) → (اول, آخر) بر اساس صفحهٔ چاپی.
PHYS_SUBRANGE = {
    (2, 12, 1): (1, 13),    # از ابتدای فصل تا پایان «حرکت با سرعت ثابت»
    (3, 10, 4): (83, 95),   # تا ابتدای «تغییر حالت‌های ماده»
    (3, 12, 1): (13, 26),   # از ابتدای «حرکت با سرعت ثابت» تا انتهای فصل
    (4, 12, 2): (27, 32),   # تا ابتدای «نیروی اصطکاک»
    (5, 12, 2): (33, 52),   # تا ابتدای «تکانه و قانون دوم نیوتون»
    (7, 11, 2): (39, 55),   # تا ابتدای «توان در مدارهای الکتریکی»
    (7, 12, 3): (53, 64),   # تا ابتدای «موج و انواع آن»
    (8, 11, 2): (56, 64),   # ادامه: بعد از «توان در مدارهای الکتریکی»
    (8, 12, 3): (65, 78),   # تا ابتدای «بازتاب موج»
    (9, 11, 3): (65, 90),   # تا انتهای «ویژگی‌های مغناطیسی مواد»
    (9, 12, 3): (79, 94),   # از ابتدای «مشخصه‌های موج» تا پایان فصل
    (10, 11, 3): (91, 104), # از ابتدای «القای الکترومغناطیسی» تا پایان
    (10, 12, 4): (95, 110), # تا ابتدای «ساختار هسته»
    (11, 12, 4): (111, 125),
}

# بازه‌های جزئی شیمی (نیمهٔ فصل ۱ دوازدهم، ص ۱–۳۶).
CHEM_SUBRANGE = {
    (6, 12, 1): (1, 18),   # نیمهٔ اول، تا ابتدای «اسید و باز»
    (7, 12, 1): (13, 36),  # نیمهٔ دوم، ص ۱۳ تا ۳۶ (همان‌طور که در پوستر آمده)
}

# دوازدهم ریاضی: بازهٔ فصل ۶ تا انتهای کتاب (ص ۱۲۱–۱۴۸) یک بلوک است.
MATH_EXTRA = {(10, 12, 6): (121, 148)}


def book_pages() -> dict:
    ref = json.loads(REF.read_text(encoding="utf-8"))
    pages: dict[tuple, int] = {}
    for subj, src in (("bio", ref["bio"]), ("phys", ref["physics"]), ("chem", ref["chemistry"])):
        for grade, v in src.items():
            for ch in v["chapters"]:
                pages[(subj, int(grade), ch["no"])] = ch["end"] - ch["start"] + 1
    # ریاضی: جدول فصل→صفحه در ریپو نیست؛ این بازه‌ها از M(...) های
    # annual/curriculum.py استخراج شده‌اند (نه حدس).
    math_spans = {
        (12, 1): (1, 29), (12, 2): (31, 48), (12, 3): (49, 76), (12, 4): (77, 100),
        (12, 5): (101, 120), (12, 6): (121, 142), (12, 7): (143, 148),
        (10, 1): (1, 27), (10, 2): (28, 46), (10, 3): (47, 68), (10, 4): (69, 82),
        (10, 5): (94, 117), (10, 6): (118, 140), (10, 7): (141, 151),
        (11, 1): (1, 10), (11, 2): (19, 24), (11, 3): (25, 30), (11, 4): (31, 46),
        (11, 5): (47, 70), (11, 6): (71, 94), (11, 7): (95, 118),
    }
    for (g, ch), (a, b) in math_spans.items():
        pages[("math", g, ch)] = b - a + 1
    return pages


def main() -> int:
    pages = book_pages()
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))
    # صفحهٔ کل هر درس از printed_content_end کتاب‌های فعال گرفته می‌شود،
    # نه از جمع فصل‌ها. دلیل واقعی: جدول فصل→صفحهٔ ریاضی در ریپو کامل نیست
    # (جمع فصل‌ها ۳۹۷ می‌شود ولی کتاب ۴۸۴ صفحه است)؛ اگر جمع فصل‌ها را
    # مخرج بگیریم، ضریب پوشش باد می‌کند. منبع مرجع: curriculum-reference.json.
    ref = json.loads(REF.read_text(encoding="utf-8"))
    end_by_key = {b["key"]: b["printed_content_end"] for b in ref["books"]}
    total_book = {
        s: sum(end_by_key[k] for k in end_by_key if k.startswith(prefix))
        for s, prefix in (("bio", "b"), ("math", "m"), ("phys", "p"), ("chem", "c"))
    }
    chapter_sum = {s: sum(v for (ss, _, _), v in pages.items() if ss == s) for s in ("bio", "math", "phys", "chem")}

    rows = []
    print("%-4s %6s %6s %6s %6s" % ("ردیف", "زیست", "ریاضی", "فیزیک", "شیمی"))
    for row in matrix["rows"]:
        stage = row["stage"]
        rec = {"stage": stage}
        if stage == 12:
            for col, sk in COLS.items():
                rec[sk] = None
            rec["note"] = "ردیف جامع — محتوای تازه ندارد؛ مرور کامل پایهٔ دوازدهم"
            rows.append(rec)
            print("%-4d %s" % (stage, "   جامع کامل پایهٔ دوازدهم"))
            continue
        for col, sk in COLS.items():
            cbg = row[col]["chapters_by_grade"] or {}
            n = 0
            for grade, chs in cbg.items():
                g = int(grade)
                for ch in chs:
                    for table, prefix in ((PHYS_SUBRANGE, "phys"), (CHEM_SUBRANGE, "chem"), (MATH_EXTRA, "math")):
                        key = (stage, g, ch)
                        if sk == prefix and key in table:
                            a, b = table[key]
                            n += b - a + 1
                            break
                    else:
                        n += pages.get((sk, g, ch), 0)
            rec[sk] = n
        rows.append(rec)
        print("%-4d %6s %6s %6s %6s" % (stage, rec["bio"], rec["math"], rec["phys"], rec["chem"]))

    totals = {sk: sum(r[sk] for r in rows if r.get(sk)) for sk in ("bio", "math", "phys", "chem")}
    print()
    print("جمع صفحهٔ ردیف‌های ۱–۱۱:", totals)
    print("صفحهٔ کل کتاب سه پایه (printed_content_end):", total_book)
    print("جمع صفحات فصل‌ها (برای مقایسه):", chapter_sum)
    gap = {k: total_book[k] - chapter_sum[k] for k in total_book}
    print("شکاف جدول فصل (باید ۰ باشد به‌جز ریاضی):", gap)
    print("ضریب پوشش:", {k: round(totals[k] / total_book[k], 3) for k in totals})

    payload = {
        "$comment": "خروجی scripts/load_profile.py — بازتولیدشدنی. صفحه‌ها از curriculum-reference.json و بازه‌های جزئی از متن پوستر.",
        "rows": rows,
        "totals": totals,
        "book_pages": total_book,
        "chapter_table_sum": chapter_sum,
        "chapter_table_gap": {k: total_book[k] - chapter_sum[k] for k in total_book},
        "coverage_multiple": {k: round(totals[k] / total_book[k], 3) for k in totals},
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nنوشته شد: {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
