#!/usr/bin/env python3
"""کنترل سازندهٔ برنامه — «هیچ صفحه‌ای گم نشود، هیچ قانونی نشکند».

این اسکریپت همان چیزی است که تفاوت «برنامهٔ نوشته‌شده» با «فهرست آرزوها» را
می‌سازد. پنج چیز را assert می‌کند:

۱. قرارداد هفته: ۲۷ باکس / ۴۷ ساعت / ۴۹۵ تست، و ساعت و تست هر روز.
۲. جمع صفحه‌های ۲۸ برگ **دقیقاً** برابر `data/load-profile.json` باشد.
   اگر یکی نباشد، یک صفحه بی‌صدا از برنامه افتاده یا دوبار شمرده شده.
۳. هر برگ ≥ ۱ باکس مطالعه برای هر درس (در کل هفته) — وگرنه برگ فقط تست است.
۴. هیچ عنوان تکراری در دو باکس **مطالعهٔ** یک درس در یک هفته نباشد
   (تکرار = محتوای جعلی).
۵. برگ‌های ۲۳–۲۸ (مرور) هیچ صفحهٔ تازه‌ای ادعا نکنند.

اجرا:  python3 rescue/scripts/verify_program.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import contract  # noqa: E402
from engine.build_program import build_program  # noqa: E402
from engine.build_program import SUBJECT_TO_COLUMN  # noqa: E402
from engine.units import stage_units  # noqa: E402

# نام فارسی کوتاه → کلید ستون ماتریس
COLUMN_FA = SUBJECT_TO_COLUMN

LOAD = ROOT / "data" / "load-profile.json"

fails: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        fails.append(msg)


def main() -> int:
    plans = build_program()
    load = json.loads(LOAD.read_text(encoding="utf-8"))

    # --- ۱ ---
    check(len(plans) == 28, f"تعداد برگ {len(plans)} ≠ ۲۸")
    for p in plans:
        try:
            contract.validate_week(p.boxes)
        except contract.ContractError as e:
            fails.append(f"برگ {p.sheet.index}: {e}")

    # --- ۲ ---
    got = {k: sum(p.pages.get(k, 0) for p in plans) for k in ("زیست", "ریاضی", "فیزیک", "شیمی")}
    want = {"زیست": load["totals"]["bio"], "ریاضی": load["totals"]["math"],
            "فیزیک": load["totals"]["phys"], "شیمی": load["totals"]["chem"]}
    for k in want:
        check(got[k] == want[k], f"جمع صفحهٔ {k}: برنامه {got[k]} ≠ پروفایل {want[k]}")

    # --- ۲ب: جمع هفتگی هر مرحله = جمع واحدهای آن مرحله ---
    for stage in range(1, 12):
        wk = {k: sum(p.pages.get(k, 0) for p in plans if p.sheet.stage_no == stage)
              for k in ("زیست", "ریاضی", "فیزیک", "شیمی")}
        for k, col in COLUMN_FA.items():
            exp = sum(u.pages for u in stage_units(stage, col))
            check(wk[k] == exp, f"R{stage} {k}: هفتگی {wk[k]} ≠ واحد {exp}")

    # --- ۳ ---
    for p in plans:
        for subject in contract.RULES:
            sb = [b for b in p.boxes if b["subject"] == subject]
            check(any(b["tests"] == 0 for b in sb),
                  f"برگ {p.sheet.index} {subject}: هیچ باکس مطالعه ندارد")

    # --- ۴ ---
    for p in plans:
        for subject in contract.RULES:
            titles = [b["topic"] for b in p.boxes if b["subject"] == subject and b["tests"] == 0]
            dup = [t for t, n in Counter(titles).items() if n > 1]
            check(not dup, f"برگ {p.sheet.index} {subject}: عنوان مطالعهٔ تکراری {dup}")

    # --- ۵ ---
    for p in plans:
        if p.sheet.stage_no >= 12:
            tot = sum(p.pages.values())
            check(tot == 0, f"برگ مرور {p.sheet.index}: {tot} صفحهٔ تازه ادعا می‌کند")
            check(all(b["cycle"] == "review" for b in p.boxes),
                  f"برگ مرور {p.sheet.index}: باکس غیرمرور دارد")

    print(f"برگ‌ها: {len(plans)}")
    print(f"صفحه‌ها: {got}")
    print(f"ساعت کل: {sum(sum(b['hours'] for b in p.boxes) for p in plans)}")
    print(f"تست کل: {sum(sum(b['tests'] for b in p.boxes) for p in plans)}")
    if fails:
        print(f"\nFAIL — {len(fails)} مورد:")
        for f in fails:
            print("  ❌", f)
        return 1
    print("\nPASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
