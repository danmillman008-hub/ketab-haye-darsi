"""قرارداد فرمول هفتگی — استخراج‌شده از annual/curriculum.py و AI_PLANNING_PLAYBOOK.md.

اینجا فقط **قانون** است، نه داده. هر عددی که اینجا هست، در ریپوی اصلی
assert شده بود؛ اگر روزی استثنا لازم شد، باید در budget.json ثبت شود
(مثل استثنای ۱۵ آبان) و این فایل دست‌نخورده بماند.
"""
from __future__ import annotations

from dataclasses import dataclass

DAYS = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه"]
EXAM_DAY = "جمعه"

# الگوی روزها: شنبه/دوشنبه/چهارشنبه = زیست+ریاضی · یکشنبه/سه‌شنبه/پنجشنبه = فیزیک+شیمی
DAY_PATTERN = [
    ("زیست", "ریاضی"),
    ("فیزیک", "شیمی"),
    ("زیست", "ریاضی"),
    ("فیزیک", "شیمی"),
    ("زیست", "ریاضی"),
    ("فیزیک", "شیمی"),
]

# ساعت و تست هر روز — قفل‌شده در annual/scripts/build_data.py
DAY_HOURS = [8, 7, 9, 7, 9, 7]
DAY_TESTS = [70, 55, 100, 85, 100, 85]

WEEK_BOXES = 27
WEEK_HOURS = 47
WEEK_TESTS = 495


@dataclass(frozen=True)
class SubjectRule:
    """قانون یک درس در یک هفتهٔ کامل."""

    name: str
    boxes: int
    hours: int
    tests: int
    study_hours_per_day: int  # باکس مطالعه/درسنامه
    test_boxes: int
    tests_per_box: int
    test_box_hours: int


RULES = {
    "زیست": SubjectRule("زیست", boxes=9, hours=15, tests=120,
                        study_hours_per_day=1, test_boxes=6, tests_per_box=20, test_box_hours=2),
    "ریاضی": SubjectRule("ریاضی", boxes=6, hours=11, tests=150,
                         study_hours_per_day=1, test_boxes=5, tests_per_box=30, test_box_hours=2),
    "فیزیک": SubjectRule("فیزیک", boxes=6, hours=12, tests=150,
                         study_hours_per_day=2, test_boxes=5, tests_per_box=30, test_box_hours=2),
    "شیمی": SubjectRule("شیمی", boxes=6, hours=9, tests=75,
                        study_hours_per_day=1, test_boxes=3, tests_per_box=25, test_box_hours=2),
}


class ContractError(ValueError):
    """ورودی با قرارداد نمی‌خواند. همیشه fail-fast."""


def validate_week(boxes: list[dict]) -> None:
    """اعتبارسنجی یک هفتهٔ کامل باکس‌ها (۲۷ باکس / ۴۷ ساعت / ۴۹۵ تست / ترتیب درست)."""
    if len(boxes) != WEEK_BOXES:
        raise ContractError(f"تعداد باکس هفته {len(boxes)} است، باید {WEEK_BOXES} باشد")

    hours = sum(b["hours"] for b in boxes)
    tests = sum(b["tests"] for b in boxes)
    if hours != WEEK_HOURS:
        raise ContractError(f"ساعت هفته {hours} است، باید {WEEK_HOURS} باشد")
    if tests != WEEK_TESTS:
        raise ContractError(f"تست هفته {tests} است، باید {WEEK_TESTS} باشد")

    for day in range(6):
        day_boxes = [b for b in boxes if b.get("day") == day]
        if sum(b["hours"] for b in day_boxes) != DAY_HOURS[day]:
            raise ContractError(f"ساعت روز {DAYS[day]} با {DAY_HOURS[day]} نمی‌خواند")
        if sum(b["tests"] for b in day_boxes) != DAY_TESTS[day]:
            raise ContractError(f"تست روز {DAYS[day]} با {DAY_TESTS[day]} نمی‌خواند")
        expected = DAY_PATTERN[day]
        seen = {b["subject"].split()[0] for b in day_boxes}
        if seen != set(expected):
            raise ContractError(f"درس‌های روز {DAYS[day]} باید {expected} باشند، هست {seen}")

        # قانون ۵: مطالعه/درسنامه قبل از اولین تست همان درس **در همان روز**.
        # ⚠️ اصلاح: نسخهٔ اول این قانون می‌گفت هر درس باید هر روز باکس مطالعه
        # داشته باشد — ولی برنامهٔ واقعی ریپو این‌طور نیست (ریاضی فقط شنبه و
        # فیزیک فقط یکشنبه باکس مطالعه دارد؛ بقیهٔ روزها دو باکس تست‌اند).
        # آن نسخه روی برگ واقعی ۱۴۰۵-۱۱-۰۹ می‌شکست. قانون درست:
        #   * اگر درسی در روزی باکس مطالعه دارد، باید پیش از تست‌هایش باشد.
        #   * هر درس باید **در کل هفته** حداقل یک باکس مطالعه داشته باشد.
        for subject in expected:
            subj = [b for b in day_boxes if b["subject"].startswith(subject)]
            first_study = next((i for i, b in enumerate(subj) if b["tests"] == 0), None)
            first_test = next((i for i, b in enumerate(subj) if b["tests"] > 0), None)
            if first_study is not None and first_test is not None and first_study > first_test:
                raise ContractError(f"در {subject} روز {DAYS[day]} تست قبل از مطالعه آمده")

    # قانون ۵ب: هر درس در کل هفته حداقل یک باکس مطالعه دارد
    for subject in RULES:
        subj = [b for b in boxes if b["subject"].startswith(subject)]
        if not any(b["tests"] == 0 for b in subj):
            raise ContractError(f"درس {subject} در کل هفته هیچ باکس مطالعه ندارد")


def validate_reading_minimum(box: dict) -> None:
    """قانون ۲: عنوان باید نام مبحث داشته باشد، نه فقط شماره."""
    topic = (box.get("topic") or "").strip()
    if len(topic) < 8:
        raise ContractError(f"عنوان باکس خیلی کوتاه/عددی است: {topic!r}")
    banned = ["فصل۱ گ", "بازهٔ عددی ماز", "ص ماز", "طبق فرمول", "برای حفظ بودجه"]
    for word in banned:
        if word in topic:
            raise ContractError(f"متن ممنوع در عنوان: {word!r}")


if __name__ == "__main__":
    print("قرارداد هفته:")
    print(f"  {WEEK_BOXES} باکس · {WEEK_HOURS} ساعت · {WEEK_TESTS} تست")
    print(f"  ساعت روزها: {DAY_HOURS}  (جمع {sum(DAY_HOURS)})")
    print(f"  تست روزها : {DAY_TESTS}  (جمع {sum(DAY_TESTS)})")
    for name, r in RULES.items():
        print(f"  {name}: {r.boxes} باکس · {r.hours} ساعت · {r.tests} تست")
    total = sum(r.boxes for r in RULES.values())
    assert total == WEEK_BOXES, f"جمع باکس درس‌ها {total} ≠ {WEEK_BOXES}"
    print(f"  جمع باکس‌های چهار درس = {total} = WEEK_BOXES ✅")
