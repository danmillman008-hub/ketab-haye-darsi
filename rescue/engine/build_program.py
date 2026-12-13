"""سازندهٔ برنامهٔ کامل چتر نجات — ۲۸ برگ هفتگی، ۲۷ باکس در هر برگ.

ورودی‌ها (همه از داده، هیچ عدد دستی):
  data/stages.json            ← تاریخ آزمون‌ها (تقویم)
  data/curriculum-matrix.json ← چه فصلی در چه مرحله‌ای
  data/curriculum-reference.json ← عنوان گفتار/بخش و بازهٔ صفحه
  engine/contract.py          ← قانون هفته (۲۷/۴۷/۴۹۵، ساعت و تست روز)
  engine/units.py             ← واحدهای محتوایی هر (مرحله، درس)

الگوریتم
--------
۱. تقویم: ۲۸ برگ از `calendar.py`. هر برگ به یک مرحله و شمارهٔ هفته داخل آن
   مرحله وصل است.
۲. برای هر (برگ، درس) یک فهرست واحد می‌گیریم. اگر مرحله ۲ هفته است، واحدها
   بین دو هفته **به نسبت صفحه** شکسته می‌شوند، نه به نسبت تعداد.
۳. هر درس در هر هفته exact تعداد باکس/ساعت/تست خودش را دارد (قرارداد).
   باکس‌های مطالعه (tests=0) در ابتدای روز، بعد باکس‌های تست.
۴. همه‌چیز با `contract.validate_week` و کنترل‌های صفحه اعتبارسنجی می‌شود.

قانون صفحهٔ صفر
----------------
هیچ باکسی «بی‌محتوا» نوشته نمی‌شود. اگر یک (مرحله، درس) در آن هفته محتوای
تازه ندارد (۶ برگ پایانی)، باکس‌های آن با «مرور هدفمند + آزمون» و
منبع صریح (`cycle: "review"`) پر می‌شوند، نه اینکه خالی بماند یا صفحهٔ
تکراری بگیرد. این تنها جایی است که محتوا از حافظه ساخته نمی‌شود.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from . import contract
from .calendar import Sheet, build_sheets
from .units import GRADE_FA, SUBJECT_KEY, Unit, fa_num, stage_units, unit_title

ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "data" / "curriculum-matrix.json"
STAGES = ROOT / "data" / "stages.json"
REF = ROOT / "data" / "curriculum-reference.json"

# نام درسی که در باکس می‌نویسیم → کلید ماتریس
SUBJECT_TO_COLUMN = {
    "زیست": "زیست‌شناسی",
    "ریاضی": "ریاضی",
    "فیزیک": "فیزیک",
    "شیمی": "شیمی",
}

DAY_ORDER = ["زیست", "ریاضی", "فیزیک", "شیمی"]

_MATRIX_STAGES: set[int] | None = None


def _matrix_stage_nos() -> set[int]:
    global _MATRIX_STAGES
    if _MATRIX_STAGES is None:
        _MATRIX_STAGES = {r["stage"] for r in json.loads(MATRIX.read_text(encoding="utf-8"))["rows"]}
    return _MATRIX_STAGES


@dataclass
class SheetPlan:
    sheet: Sheet
    boxes: list[dict] = field(default_factory=list)
    pages: dict = field(default_factory=dict)
    gaps: list[str] = field(default_factory=list)


def _split(units: list[Unit], weeks: int, week_index: int) -> list[Unit]:
    """برش **دقیق صفحه‌ای** واحدها روی `weeks` هفته.

    نسخهٔ اول واحدهای هم‌مرز را در هر دو هفته می‌گذاشت و صفحه‌ها دوبار شمرده
    می‌شدند (R1 فیزیک: ۵۲ صفحهٔ واحد → ۸۲ صفحهٔ هفتگی). اینجا برش بر اساس
    آفست تجمعی صفحه انجام می‌شود و واحدی که روی مرز می‌افتد **از وسط صفحه**
    به دو تکهٔ پیوسته تقسیم می‌شود، پس:

        sum(pages(week w) for w in weeks) == sum(pages(unit) for unit in units)

    یک فصل می‌تواند دو هفته طول بکشد (واقع‌بینانه است)، ولی هیچ صفحه‌ای
    دوبار شمرده نمی‌شود و هیچ صفحه‌ای گم نمی‌شود.
    """
    if weeks == 1:
        return list(units)
    total = sum(u.pages for u in units)
    if total == 0:
        return []
    lo = total * week_index / weeks
    hi = total * (week_index + 1) / weeks
    out: list[Unit] = []
    acc = 0
    for u in units:
        a, b = acc, acc + u.pages
        acc = b
        s0, s1 = max(a, lo), min(b, hi)
        if s1 <= s0:
            continue
        # آفست → شمارهٔ صفحه (واحد پیوسته است)
        ps = u.start + round(s0 - a)
        pe = u.start + round(s1 - a) - 1
        if pe < ps:
            continue
        if (s0, s1) == (a, b):
            out.append(u)
        else:
            tag = " (ادامه)" if s0 > a else " (بخش اول)"
            out.append(Unit(u.subject, u.grade, u.chapter, u.label + tag, ps, pe, u.kind))
    return out


# جدول واقعی باکس‌ها در یک روز — استخراج‌شده از برگ واقعی ریپو (۱۴۰۵-۱۱-۰۹).
#
#   روز      زیست            ریاضی              فیزیک            شیمی
#   شنبه     ۱م+۲ت =۵h/۴۰t  ۱م+۱ت =۳h/۳۰t     —                 —
#   یکشنبه   —               —                 ۱م(۲h)+۱ت =۴h/۳۰t  ۱م+۱ت =۳h/۲۵t
#   دوشنبه   همان شنبه       ۲ت    =۴h/۶۰t      —                 —
#   سه‌شنبه   —               —                 ۲ت    =۴h/۶۰t      همان یکشنبه
#   چهارشنبه همان شنبه       ۲ت    =۴h/۶۰t      —                 —
#   پنجشنبه  —               —                 ۲ت    =۴h/۶۰t      همان یکشنبه
#
# نکتهٔ مهم: باکس «مطالعه» هر درس **همهٔ روزها** نیست. ریاضی فقط شنبه و فیزیک
# فقط یکشنبه باکس مطالعه دارد؛ بقیهٔ روزهایشان دو باکس تست است. این الگو با
# ۲۷/۴۷/۴۹۵ و با ساعت و تست هر روز دقیقاً می‌خواند.
STUDY_DAYS = {"زیست": (0, 2, 4), "ریاضی": (0,), "فیزیک": (1,), "شیمی": (1, 3, 5)}
TEST_BOXES = {
    "زیست": {0: 2, 2: 2, 4: 2},
    "ریاضی": {0: 1, 2: 2, 4: 2},
    "فیزیک": {1: 1, 3: 2, 5: 2},
    "شیمی": {1: 1, 3: 1, 5: 1},
}


def _day_slots(subject: str, day: int) -> list[tuple[str, int, int]]:
    """[(kind, hours, tests)] برای یک درس در یک روز."""
    rule = contract.RULES[subject]
    slots: list[tuple[str, int, int]] = []
    if day in STUDY_DAYS[subject]:
        slots.append(("study", rule.study_hours_per_day, 0))
    for _ in range(TEST_BOXES[subject].get(day, 0)):
        slots.append(("test", rule.test_box_hours, rule.tests_per_box))
    return slots


def _grade12_review_units(column: str) -> list[Unit]:
    """فصل‌های پایهٔ دوازدهم برای برگ‌های جامع/مرور.

    پوستر برای ردیف ۱۲ در هر چهار درس می‌نویسد «جامع کامل پایهٔ دوازدهم».
    پس محتوای این برگ‌ها از **فصل‌های واقعی دوازدهم همان درس** می‌آید، نه از
    حافظه و نه از یک عنوان کلی تکراری. صفحه‌ها صفر شمرده می‌شوند (مرور است،
    نه محتوای تازه) و `verify_program.py` همین را assert می‌کند.
    """
    ref = json.loads(REF.read_text(encoding="utf-8"))
    subj = SUBJECT_KEY[column]
    out: list[Unit] = []
    if subj == "math":
        for seg in ref["math"]["segments_by_grade"]["12"]:
            a, b = seg["range"]
            out.append(Unit("math", 12, 0, seg["topic"], a, b, "review"))
        return out
    book = ref["bio" if subj == "bio" else ("physics" if subj == "phys" else "chemistry")]["12"]
    for ch in book["chapters"]:
        out.append(Unit(subj, 12, ch["no"], f"فصل {fa_num(ch['no'])}: {ch['title']}",
                        ch["start"], ch["end"], "review"))
    return out


MIN_SLICE_PAGES = 4  # زیر این آستانه، برش محتوا را تکه‌تکه می‌کند نه دقیق‌تر


def _slice_to(units: list[Unit], n: int) -> list[Unit]:
    """اگر صفحه به‌قدر کافی هست، واحدها را به `n` برش پیوسته بشکن.

    فقط وقتی که سهم هر برش دست‌کم `MIN_SLICE_PAGES` صفحه باشد. دلیل واقعی:
    زیست ردیف ۱ فقط ۳۲ صفحه دارد ولی ۹ باکس؛ برش ۹تایی، تکه‌های ۱ صفحه‌ای
    می‌ساخت («بخش ۴/۹ — ص ۶–۶») که نه خواندنی است نه برنامه. در آن حالت
    واحدها دست‌نخورده می‌مانند و تکرار صریح برچسب می‌خورد (نگاه کنید به
    `_label_for`).
    """
    if n <= 0 or not units or len(units) >= n:
        return units
    total_pages = sum(u.pages for u in units)
    if total_pages < n * MIN_SLICE_PAGES:
        return units
    out: list[Unit] = []
    bounds = [round(total_pages * i / n) for i in range(n + 1)]
    cursor, acc = 0.0, 0
    for i in range(n):
        lo, hi = bounds[i], bounds[i + 1]
        if hi <= lo:
            continue
        while cursor < len(units) and acc + units[int(cursor)].pages <= lo:
            acc += units[int(cursor)].pages
            cursor += 1
        u = units[int(cursor)]
        s0, s1 = max(acc, lo), min(acc + u.pages, hi)
        ps, pe = u.start + int(s0 - acc), u.start + int(s1 - acc) - 1
        if pe >= ps:
            label = u.label if (s0, s1) == (acc, acc + u.pages) else f"{u.label} — بخش {fa_num(i + 1)} از {fa_num(n)}"
            out.append(Unit(u.subject, u.grade, u.chapter, label, ps, pe, u.kind))
    return out or units


def _rotate(units: list[Unit], n: int) -> list[Unit | None]:
    """برای برگ‌های مرور: هر باکس یک فصل **متفاوت** می‌گیرد، نه یک بازهٔ تکراری."""
    if not units:
        return [None] * n
    return [units[i % len(units)] for i in range(n)]


def _assign_proportional(units: list[Unit], n_slots: int) -> list[Unit | None]:
    """تخصیص `n_slots` باکس روی واحدها به نسبت صفحه، به ترتیب زمانی."""
    units = _slice_to(units, n_slots)
    if not units or n_slots <= 0:
        return [None] * n_slots
    total = sum(u.pages for u in units)
    if total <= 0:
        return [units[0]] * n_slots
    out: list[Unit | None] = []
    acc = [0]
    for u in units:
        acc.append(acc[-1] + u.pages)
    for j in range(n_slots):
        pos = (j + 0.5) / n_slots * total
        for i, u in enumerate(units):
            if acc[i] <= pos < acc[i + 1] or (i == len(units) - 1 and pos >= acc[i]):
                out.append(u)
                break
        else:
            out.append(units[-1])
    return out


def build_sheet(sheet: Sheet, weeks_in_stage: int, week_index: int,
                units_cache: dict) -> SheetPlan:
    plan = SheetPlan(sheet=sheet)
    stage = sheet.stage_no
    # مرحلهٔ ۱۲ (جامع کامل دوازدهم) و ۱۳ (هفتهٔ پیش از جامع سوم) محتوای تازه
    # ندارند: هر دو مرورند. هیچ ردیفی در ماتریس برایشان نیست و نباید ساخت.
    is_comprehensive = stage not in _matrix_stage_nos()

    per_subject_units: dict[str, list[Unit]] = {}
    for subject, column in SUBJECT_TO_COLUMN.items():
        if is_comprehensive:
            per_subject_units[subject] = []
            continue
        key = (stage, column)
        if key not in units_cache:
            units_cache[key] = stage_units(stage, column)
        per_subject_units[subject] = _split(units_cache[key], weeks_in_stage, week_index)

    # --- فهرست باکس‌های هر درس در طول هفته، به ترتیب زمانی ---
    subject_slots: dict[str, list[tuple[int, str, int, int]]] = {}
    for day in range(6):
        for subject in contract.DAY_PATTERN[day]:
            for kind, hours, tests in _day_slots(subject, day):
                subject_slots.setdefault(subject, []).append((day, kind, hours, tests))

    # --- تخصیص واحد به باکس‌ها ---
    assigned: dict[str, dict[int, Unit]] = {}
    for subject, slots in subject_slots.items():
        column = SUBJECT_TO_COLUMN[subject]
        units = per_subject_units[subject]
        if not units:
            units = _grade12_review_units(column)
        picks = (_rotate(units, len(slots)) if units and units[0].kind == "review"
                 else _assign_proportional(units, len(slots)))
        if units and units[0].kind == "review":
            # هر برگ هفتهٔ متفاوتی از فصل‌ها را مرور می‌کند (offset هفتگی)
            off = (sheet.stage_no * 3 + max(sheet.week_in_stage - 1, 0)) % max(len(units), 1)
            picks = [units[(off + i) % len(units)] for i in range(len(picks))]
        assigned[subject] = {i: u for i, u in enumerate(picks) if u is not None}

    boxes: list[dict] = []
    seen_kind: dict[tuple, set] = {}
    for day in range(6):
        for subject in contract.DAY_PATTERN[day]:
            column = SUBJECT_TO_COLUMN[subject]
            for idx, (d, kind, hours, tests) in enumerate(subject_slots[subject]):
                if d != day:
                    continue
                u = assigned[subject][idx]
                key = (u.grade, u.chapter, u.start, u.end, u.label)
                seen = seen_kind.setdefault((subject, kind), set())
                repeat = key in seen
                seen.add(key)
                if kind == "study":
                    if u.kind == "review":
                        # در برگ مرور، هر باکس مطالعه یک فصل متفاوت را مرور می‌کند
                        topic = (f"مرور پایهٔ دوازدهم: {u.label} — "
                                 f"ص {fa_num(u.start)}–{fa_num(u.end)}")
                    elif repeat:
                        topic = f"مرور و تثبیت: {u.label} — ص {fa_num(u.start)}–{fa_num(u.end)}"
                    else:
                        topic = unit_title(u, column)
                else:
                    topic = (f"تست تکمیلی {u.label} — ص {fa_num(u.start)}–{fa_num(u.end)}" if repeat
                             else f"تست {u.label} — ص {fa_num(u.start)}–{fa_num(u.end)}")
                boxes.append({
                    "day": day, "subject": subject, "kind": kind,
                    "hours": hours, "tests": tests,
                    "topic": topic, "cycle": u.kind,
                })

    for day in range(6):
        day_boxes = [b for b in boxes if b["day"] == day]
        assert sum(b["hours"] for b in day_boxes) == contract.DAY_HOURS[day], (
            f"برگ {sheet.index} روز {day}: ساعت {sum(b['hours'] for b in day_boxes)} != {contract.DAY_HOURS[day]}")
        assert sum(b["tests"] for b in day_boxes) == contract.DAY_TESTS[day], (
            f"برگ {sheet.index} روز {day}: تست {sum(b['tests'] for b in day_boxes)} != {contract.DAY_TESTS[day]}")

    for subject, rule in contract.RULES.items():
        sb = [b for b in boxes if b["subject"] == subject]
        assert len(sb) == rule.boxes, f"برگ {sheet.index} {subject}: {len(sb)} باکس != {rule.boxes}"
        assert sum(b["hours"] for b in sb) == rule.hours, (
            f"برگ {sheet.index} {subject}: ساعت {sum(b['hours'] for b in sb)} != {rule.hours}")
        assert sum(b["tests"] for b in sb) == rule.tests, (
            f"برگ {sheet.index} {subject}: تست {sum(b['tests'] for b in sb)} != {rule.tests}")

    assert len(boxes) == contract.WEEK_BOXES
    assert sum(b["hours"] for b in boxes) == contract.WEEK_HOURS
    assert sum(b["tests"] for b in boxes) == contract.WEEK_TESTS

    # --- پاس نهایی: رفع تکرار صریح، نه خاموش ---
    # اگر یک درس در یک هفته بیشتر از تعداد فصل‌های موجود باکس مطالعه داشته باشد
    # (شیمی: ۳ باکس، ۴ فصل، ولی چرخش هفتگی می‌تواند تکرار بسازد)، تکرارها با
    # شمارهٔ دور برچسب می‌گیرند تا هیچ دو باکسی عنوان یکسان نداشته باشد.
    for subject in contract.RULES:
        seen: dict[str, int] = {}
        for b in boxes:
            if b["subject"] != subject or b["kind"] != "study":
                continue
            t = b["topic"]
            if t in seen:
                seen[t] += 1
                b["topic"] = f"{t} — دور {fa_num(seen[t])}"
            else:
                seen[t] = 1

    plan.boxes = boxes
    plan.pages = {s: sum(u.pages for u in us) for s, us in per_subject_units.items()}
    return plan


def build_program() -> list[SheetPlan]:
    sheets = build_sheets()
    cache: dict = {}
    plans: list[SheetPlan] = []
    for sh in sheets:
        plans.append(build_sheet(sh, sh.weeks_in_stage, sh.week_in_stage - 1, cache))
    return plans


if __name__ == "__main__":
    plans = build_program()
    print(f"{len(plans)} برگ")
    tot = {"زیست": 0, "ریاضی": 0, "فیزیک": 0, "شیمی": 0}
    for p in plans:
        for k in tot:
            tot[k] += p.pages.get(k, 0)
        print(f"برگ {p.sheet.index:>2} | مرحله {p.sheet.stage_no:>2} هفته {p.sheet.week_in_stage}"
              f"/{p.sheet.weeks_in_stage} | {p.sheet.start_jalali} → {p.sheet.exam_jalali}"
              f" | {p.pages}")
    print("جمع صفحه:", tot, "=", sum(tot.values()))
