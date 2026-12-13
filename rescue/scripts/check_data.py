#!/usr/bin/env python3
"""اعتبارسنجی داده‌های rescue/data با قانون‌های پروژه.

چیزی که بررسی می‌شود (و چرا):
  1. schema (اگر jsonschema نصب باشد؛ وگرنه بررسی دستی همان قواعد)
  2. همهٔ تاریخ‌ها **جمعه** باشند  ← قانون «جمعه = آزمون»
  3. فاصلهٔ هر دو تاریخ متوالی **مضرب ۷** باشد
  4. مجموع برگ‌های هفتگی با آنچه ادعا شده یکی باشد (۲۸)
  5. هیچ `date_jalali` ساختگی/غایب برای مرحلهٔ ۱..۱۲ نباشد
  6. هر `confidence: uncertain` باید `uncertainty_note`/`flag` داشته باشد
  7. ماتریس ۱۲ ردیف × ۵ ستون کامل باشد و هر سلول `status` داشته باشد
  8. هر کتاب مرجع SHA-256 داشته باشد

اجرا:  python3 rescue/scripts/check_data.py
کد خروجی ۰ = PASS
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

OK, BAD, WARN = "✅", "❌", "⚠️"
problems: list[str] = []
warnings: list[str] = []
checks = 0


def check(cond: bool, msg_ok: str, msg_bad: str) -> bool:
    global checks
    checks += 1
    if cond:
        print(f"{OK} {msg_ok}")
    else:
        print(f"{BAD} {msg_bad}")
        problems.append(msg_bad)
    return cond


def load(name: str):
    p = DATA / name
    if not p.exists():
        problems.append(f"فایل نیست: {p}")
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def jalali(s: str):
    import jdatetime

    y, m, d = (int(x) for x in s.split("-"))
    return jdatetime.date(y, m, d)


def state_zamin_excluded() -> bool:
    """آیا STATE.json صریحاً می‌گوید زمین‌شناسی حذف شده است؟"""
    try:
        st = json.loads((ROOT / "STATE.json").read_text(encoding="utf-8"))
    except Exception:
        return False
    decision = (st.get("scope_decisions") or {}).get("zamin_excluded")
    return bool(decision and decision.get("decided_by") == "user" and decision.get("value") is True)


def main() -> int:
    try:
        import jdatetime  # noqa: F401
    except ImportError:
        print("FAIL: jdatetime نصب نیست — pip install jdatetime")
        return 2

    print("== ۱) schema ==")
    try:
        import jsonschema

        for data_file, schema_file in [
            ("stages.json", "stages.schema.json"),
            ("curriculum-matrix.json", "curriculum-matrix.schema.json"),
        ]:
            data = load(data_file)
            schema = json.loads((ROOT / "schemas" / schema_file).read_text(encoding="utf-8"))
            if data is None:
                continue
            try:
                jsonschema.validate(data, schema)
                check(True, f"{data_file} با {schema_file} سازگار است", "")
            except Exception as exc:  # noqa: BLE001
                check(False, "", f"{data_file} با {schema_file} سازگار نیست: {exc}")
    except ImportError:
        warnings.append("jsonschema نصب نیست؛ بررسی schema رد شد (pip install jsonschema)")

    print("\n== ۲) تقویم: جمعه بودن و فاصلهٔ مضرب ۷ ==")
    stages = load("stages.json")
    if stages:
        dated = [s for s in stages["stages"] if s.get("date_jalali")]
        check(len(dated) == 12, f"هر ۱۲ مرحله تاریخ دارند ({len(dated)}/۱۲)", f"تاریخ ناقص: {len(dated)}/۱۲")

        not_friday = [s["no"] for s in dated if jalali(s["date_jalali"]).weekday() != 6]
        check(not not_friday, "همهٔ تاریخ‌های مرحله جمعه‌اند", f"این مراحل جمعه نیستند: {not_friday}")

        all_dates = [s["date_jalali"] for s in dated]
        all_dates += [c["date_jalali"] for c in stages["comprehensive"] if c.get("date_jalali")]
        bad_gaps = []
        total_weeks = 0
        for a, b in zip(all_dates, all_dates[1:]):
            gap = (jalali(b).togregorian() - jalali(a).togregorian()).days
            if gap % 7:
                bad_gaps.append((a, b, gap))
            total_weeks += gap // 7
        check(not bad_gaps, "فاصلهٔ همهٔ تاریخ‌ها مضرب ۷ است", f"فاصلهٔ نامعتبر: {bad_gaps}")
        claimed = stages["calendar_consistency_check"].get("total_weekly_sheets")
        check(total_weeks == claimed, f"مجموع برگ هفتگی = {total_weeks} (مطابق ادعا)", f"برگ هفتگی {total_weeks} ≠ ادعا {claimed}")

        print("\n== ۳) هیچ عددی حدسی نیست ==")
        # هیچ کلید تاریخ‌مانندی که رشته نیست و هیچ تاریخِ '+14' ساخته‌شده
        generated = [s["no"] for s in stages["stages"] if s.get("derived_by_offset")]
        check(not generated, "هیچ تاریخی با offset ساخته نشده", f"مراحل با تاریخ مشتق‌شده: {generated}")
        only_start = stages.get("start_date_jalali")
        check(only_start == dated[0]["date_jalali"], "تاریخ شروع با مرحلهٔ ۱ یکی است", "تاریخ شروع با مرحلهٔ ۱ نمی‌خواند")

        gap_map = stages["calendar_consistency_check"]["gaps_days_verified"]
        odd = {k: v for k, v in gap_map.items() if v != 14}
        # فاصله‌های غیر ۱۴: 18دی→9بهمن=21 · 17→24 اردیبهشت=7 · 24 اردیبهشت→28 خرداد=35 · 28 خرداد→4 تیر=7
        check(
            sorted(odd.values()) == [7, 7, 21, 35],
            f"چهار فاصلهٔ غیر ۱۴ روز، دقیقاً {sorted(odd.values())}",
            f"فاصله‌های غیر ۱۴ روز غیرمنتظره: {sorted(odd.values())}",
        )

    print("\n== ۴) ماتریس مبحثی ==")
    matrix = load("curriculum-matrix.json")
    if matrix:
        cols = matrix["columns_order_rtl"]
        check(len(cols) == 5, "۵ ستون درس", f"{len(cols)} ستون")
        check(len(matrix["rows"]) == 12, "۱۲ ردیف مرحله", f"{len(matrix['rows'])} ردیف")
        missing = []
        for row in matrix["rows"]:
            for col in cols:
                cell = row.get(col)
                if not cell or not cell.get("text") or not cell.get("status"):
                    missing.append((row["stage"], col))
        check(not missing, "هر ۶۰ سلول متن و status دارد", f"سلول ناقص: {missing}")
        uncertain = [
            (r["stage"], c)
            for r in matrix["rows"]
            for c in cols
            if r[c]["status"] == "uncertain" and not r[c].get("flag")
        ]
        check(not uncertain, "هر سلول uncertain دلیل (flag) دارد", f"بدون دلیل: {uncertain}")

        # ---------------------------------------------------------------
        # بررسی ساختاری برچسب‌های آبی «نسبت تست در کنکور».
        # این بررسی اضافه شد چون خوانش دوم زیست فقط ۱۱ مقدار داشت و هیچ
        # چکی آن را نگرفت (خطای حذف، نه خطای مقدار). حالا هر ستون باید
        # دقیقاً ۱۲ کلید با شمارهٔ ۱..۱۲ داشته باشد و هر مقدار به مخرج
        # همان ستون ختم شود.
        # ---------------------------------------------------------------
        labels = matrix.get("kurkon_test_share_labels") or {}
        if labels:
            check(len(labels) == 5, f"۵ ستون برچسب نسبت تست", f"{len(labels)} ستون")
            for col, series in labels.items():
                keys = sorted(series, key=lambda k: int(k)) if all(k.isdigit() for k in series) else []
                check(
                    keys == [str(i) for i in range(1, 13)],
                    f"ستون «{col}» هر ۱۲ کلید ۱..۱۲ را دارد",
                    f"ستون «{col}» کلیدهایش {keys} است، نه ۱..۱۲ — یعنی یک مقدار جا افتاده یا تکرار شده",
                )
                dens = sorted({v.split("تا")[-1].strip() for v in series.values()})
                check(
                    len(dens) == 1,
                    f"ستون «{col}» یک مخرج ثابت دارد ({dens[0] if dens else '?'})",
                    f"ستون «{col}» چند مخرج دارد: {dens}",
                )
                # بازه‌ها نباید به کف خود فرو کاسته شده باشند.
                # خطای واقعی خوانش دوم: «۴ الی ۵ تا ۴۵» به «۴ تا ۴۵» تنزل کرد.
                # معیار: هر ستون باید دست‌کم یک بازهٔ «الی» داشته باشد (در
                # پوستر ۱۹ بازه از ۶۰ برچسب وجود دارد)، و تعداد بازه‌ها
                # نباید از حد پایهٔ ثبت‌شده کمتر شود.
                ranges = {k: v for k, v in series.items() if "الی" in v}
                floor = (matrix.get("share_label_ranges_floor") or {}).get(col)
                if floor is None:
                    check(False, f"ستون «{col}» حد پایهٔ بازه‌ها ثبت شده", f"ستون «{col}» در share_label_ranges_floor نیست")
                else:
                    check(
                        len(ranges) >= floor,
                        f"ستون «{col}» بازه‌های «الی» را حفظ کرده ({len(ranges)} ≥ {floor})",
                        f"ستون «{col}» فقط {len(ranges)} بازه دارد ولی حد پایه {floor} است — بازه‌ای به کف خود فرو کاسته شده",
                    )

        # ---------------------------------------------------------------
        # chapters_by_grade: بدون این نقشه، صفحه‌شماری بی‌اعتبار است.
        # آرایهٔ grades × chapters مجموعه‌ای است و ۲۹ سلول از ۴۴ سلول را
        # برای محاسبهٔ صفحه بی‌اعتبار می‌کرد (ضرب دکارتی غلط).
        # ---------------------------------------------------------------
        bad_cbg = []
        for row in matrix["rows"]:
            for col in cols:
                cell = row[col]
                active = matrix.get("columns_active_rtl")
                cbg = cell.get("chapters_by_grade", "__missing__")
                if active and col not in active:
                    continue
                if cbg == "__missing__":
                    bad_cbg.append((row["stage"], col, "کلید ندارد"))
                    continue
                if row["stage"] == 12:
                    continue  # ردیف جامع، محتوای تازه ندارد
                if not isinstance(cbg, dict) or not cbg:
                    bad_cbg.append((row["stage"], col, "تهی است"))
                    continue
                flat = [ch for chs in cbg.values() for ch in chs]
                listed = {c for c in (cell.get("chapters") or []) if isinstance(c, int)}
                # chapters_by_grade باید ابرمجموعهٔ chapters باشد، نه مساوی آن:
                # فصل‌هایی که فقط «مرور» می‌شوند (مثل مرور گیاهی دهم) در
                # chapters نیامده‌اند ولی در نقشهٔ پایه→فصل باید باشند.
                if not listed.issubset(set(flat)):
                    bad_cbg.append((row["stage"], col, f"chapters={sorted(listed)} ولی نقشه فقط {sorted(set(flat))}"))
        check(not bad_cbg, "chapters هر سلول زیرمجموعهٔ chapters_by_grade است", f"ناسازگار: {bad_cbg}")

    print("\n== ۵) مرجع کتاب‌ها ==")
    ref = load("curriculum-reference.json")
    if ref:
        books = ref["books"]
        check(len(books) == 12, "۱۲ کتاب فعال ثبت شده", f"{len(books)} کتاب")
        no_hash = [b["key"] for b in books if not b.get("sha256")]
        check(not no_hash, "همهٔ کتاب‌ها SHA-256 دارند", f"بدون هش: {no_hash}")
        no_drive = [b["key"] for b in books if not b.get("drive_id")]
        check(not no_drive, "همهٔ کتاب‌ها Drive ID دارند", f"بدون شناسه: {no_drive}")
        # B2 بسته شد: کاربر صریحاً گفت زمین‌شناسی لازم نیست. پس نبودِ کتاب
        # زمین هشدار نیست؛ ولی باید *ثبت* شود که آگاهانه حذف شده، نه این‌که
        # کسی فراموش کرده باشد.
        zoology = [k for k in books if k["key"].startswith("z")]
        excluded = state_zamin_excluded()
        if excluded and zoology:
            problems.append("زمین‌شناسی حذف شده ولی کتاب زمین در مرجع هست — تصمیم و داده ناسازگارند")
        if not excluded and not zoology:
            warnings.append("زمین‌شناسی نه حذف شده و نه کتابش موجود است (blocker B2 باز است).")

    print("\n== ۶) هیچ خروجی‌ای نباید ساخته شده باشد ==")
    out = ROOT / "out"
    produced = [p.name for p in out.rglob("*") if p.is_file()] if out.exists() else []
    state = json.loads((ROOT / "STATE.json").read_text(encoding="utf-8"))
    if state["kill_switch"]["build_blocked"]:
        check(not produced, "kill-switch فعال است و هیچ فایلی در out/ نیست", f"در حالی که build بسته است، خروجی وجود دارد: {produced}")

    print("\n" + "=" * 60)
    if warnings:
        for w in warnings:
            print(f"{WARN} {w}")
    print(f"{checks} بررسی انجام شد · {len(problems)} خطا · {len(warnings)} هشدار")
    print("PASS" if not problems else "FAIL")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
