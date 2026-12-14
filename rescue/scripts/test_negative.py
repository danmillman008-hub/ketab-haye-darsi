#!/usr/bin/env python3
"""تست منفی — همان درسی که ریپوی اصلی با test_regressions.py یاد گرفت.

هر کنترل باید ورودی **غلط** را رد کند، نه فقط ورودی درست را قبول کند.
این اسکریپت دادهٔ معتبر را عمداً خراب می‌کند و می‌بیند check_data.py خطا می‌دهد.

اجرا:  python3 rescue/scripts/test_negative.py
کد خروجی ۰ = همهٔ تزریق‌ها درست شناسایی شدند.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CASES = [
    {
        "name": "تاریخ غیرجمعه (۵ آذر ۱۴۰۵ = پنجشنبه) باید رد شود",
        "file": "stages.json",
        "mutate": lambda d: d["stages"][0].__setitem__("date_jalali", "1405-09-05"),
    },
    {
        "name": "فاصلهٔ غیرمضرب ۷ (۴ دی → ۱۹ دی) باید رد شود",
        "file": "stages.json",
        "mutate": lambda d: d["stages"][2].__setitem__("date_jalali", "1405-10-19"),
    },
    {
        "name": "تاریخ مشتق‌شده با offset باید رد شود",
        "file": "stages.json",
        "mutate": lambda d: d["stages"][3].__setitem__("derived_by_offset", True),
    },
    {
        "name": "مرحلهٔ بدون تاریخ باید رد شود",
        "file": "stages.json",
        "mutate": lambda d: d["stages"][5].__setitem__("date_jalali", None),
    },
    {
        "name": "سلول uncertain بدون دلیل باید رد شود",
        "file": "curriculum-matrix.json",
        "mutate": lambda d: d["rows"][0]["زیست‌شناسی"].update({"status": "uncertain"}),
    },
    {
        "name": "سلول خالی در ماتریس باید رد شود",
        "file": "curriculum-matrix.json",
        "mutate": lambda d: d["rows"][4].__setitem__("فیزیک", {}),
    },
    {
        "name": "کتاب بدون SHA-256 باید رد شود",
        "file": "curriculum-reference.json",
        "mutate": lambda d: d["books"][2].pop("sha256"),
    },
    # --- دو تزریق زیر از خطای واقعیِ خوانش دوم آمدند -----------------
    # خوانش دوم ستون زیست ۱۱ مقدار داشت (یکی جا افتاده بود) و هیچ چکی
    # آن را نگرفت. این تزریق همان حالت را بازمی‌سازد.
    {
        "name": "ستون زیست با ۱۱ مقدار (یک ردیف جا افتاده) باید رد شود",
        "file": "curriculum-matrix.json",
        "mutate": lambda d: d["kurkon_test_share_labels"]["زیست‌شناسی"].pop("7"),
    },
    {
        "name": "ستون فیزیک با مخرج ناهمگون باید رد شود",
        "file": "curriculum-matrix.json",
        "mutate": lambda d: d["kurkon_test_share_labels"]["فیزیک"].__setitem__("3", "۳ تا ۲۵"),
    },
    # بازه‌فروکاستن: «۴ الی ۵ تا ۴۵» به «۴ تا ۴۵» تنزل داده شود.
    # این همان خطای خوانش دوم است؛ باید به‌عنوان کاهش اطلاعات گرفته شود.
    {
        "name": "فروکاستن بازهٔ «الی» به کف آن باید رد شود",
        "file": "curriculum-matrix.json",
        "mutate": lambda d: d["kurkon_test_share_labels"]["زیست‌شناسی"].__setitem__("3", "۴ تا ۴۵"),
    },
]


def run_check(script: Path, workdir: Path) -> tuple[int, str]:
    """اسکریپتِ داخل کپی موقت را اجرا می‌کند، نه نسخهٔ اصلی.

    (باگ واقعی: نسخهٔ اول همین تابع، اسکریپت اصلی را اجرا می‌کرد و
     check_data.py چون ROOT را از __file__ می‌سازد، همیشه دادهٔ اصلی را
     می‌خواند؛ در نتیجه هیچ تزریقی دیده نمی‌شد. تست منفی همین را گرفت.)
    """
    proc = subprocess.run(
        [sys.executable, str(script)], cwd=str(workdir),
        capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "PYTHONPATH": ""},
    )
    return proc.returncode, proc.stdout + proc.stderr


def main() -> int:
    # check_data.py به rescue/ به‌صورت نسبی نگاه می‌کند؛ پس یک کپی موقت می‌سازیم
    tmp = Path(tempfile.mkdtemp(prefix="rescue-neg-"))
    shutil.copytree(ROOT, tmp / "rescue", ignore=shutil.ignore_patterns("engine", "out", "__pycache__"))
    check_script = tmp / "rescue" / "scripts" / "check_data.py"

    base_code, base_out = run_check(check_script, tmp / "rescue")
    ok = base_code == 0
    print(f"{'✅' if ok else '❌'} پایه (دادهٔ دست‌نخورده) باید PASS بدهد → exit={base_code}")
    if not ok:
        print(base_out[-1500:])
        return 1

    failures = 0
    for i, case in enumerate(CASES, 1):
        # بازگردانی داده‌ها
        for name in ("stages.json", "curriculum-matrix.json", "curriculum-reference.json"):
            shutil.copy(ROOT / "data" / name, tmp / "rescue" / "data" / name)
        p = tmp / "rescue" / "data" / case["file"]
        data = json.loads(p.read_text(encoding="utf-8"))
        case["mutate"](data)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

        code, out = run_check(check_script, tmp / "rescue")
        detected = code != 0
        mark = "✅" if detected else "❌"
        print(f"{mark} {i}. {case['name']} → exit={code}")
        if not detected:
            failures += 1
            print("    کنترلر خطا را ندید! (تست منفی شکست خورد)")

    shutil.rmtree(tmp, ignore_errors=True)
    print()
    if failures:
        print(f"FAIL — {failures} تزریق شناسایی نشد")
        return 1
    print(f"PASS — هر {len(CASES)} تزریق درست شناسایی شد")
    return 0


if __name__ == "__main__":
    sys.exit(main())
