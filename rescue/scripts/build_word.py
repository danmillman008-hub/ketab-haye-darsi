"""ساخت فایل Word برنامهٔ نجات روی **قالب تأییدشدهٔ رتبه‌لند**.

این فایل معادل `annual/scripts/build_word.py` در ریپوی اصلی است. چیدمان،
جدول‌ها، رنگ‌ها، حاشیه‌ها و پانوشت از `template/word_layout.py` می‌آید که
همان موتور قالب Stitch-14 است. تنها چیزی که عوض می‌شود **داده** است:

  * هر هفته = ۲ برگ (نمونهٔ تأییدشده ۴ صفحه برای ۲ هفته است)
  * هر برگ = ۳ روز (شنبه‌تا‌دوشنبه / سه‌شنبه‌تا‌پنجشنبه) + کارت آزمون در برگ دوم
  * هر روز = ۵ ردیف × ۳ ستون؛ ردیف ۰ سرروز، ردیف ۱ و ۳ باکس‌ها،
    ردیف ۲ و ۴ نوار ساعت/تست. پس هر روز ظرفیت ۶ باکس دارد.

متن داخل باکس طبق `AI_PLANNING_PLAYBOOK.md` ساخته می‌شود:
  subject (نام درس + پایه) · topic (نام واقعی مبحث/فصل/گفتار) ·
  detail (دستور کوتاه مطالعه یا تست)

و چیزهایی که طبق همان سند **ممنوع** است هرگز نوشته نمی‌شوند:
نام «ماز»، شمار حجم/تعداد صفحه، توضیح چاپ، اختلاف صفحات، «طبق فرمول»،
عنوان عددی صرف، و صفحهٔ مقدمهٔ فنی.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "template"))
sys.path.insert(0, str(ROOT))

# موتور چیدمان قالب — همان فایل ریپوی اصلی، دست‌نخورده.
import word_layout as w  # noqa: E402
from word_layout import *  # noqa: E402,F403

import branding  # noqa: E402
from engine.build_program import build_program  # noqa: E402
from engine.calendar import build_sheets  # noqa: E402

LOGO_DIR = ROOT
w.BASE = LOGO_DIR  # برند از rescue/assets/brand خوانده می‌شود


def _fa(x):
    return branding.w_fa(x)


def build_meta() -> dict:
    """برگ‌ها را به ساختار «هفته → برگ → روز → باکس» قالب تبدیل می‌کند."""
    plans = build_program()
    sheets = build_sheets()
    by_index = {p.sheet.index: p for p in plans}

    # هر هفته = ۲ برگ. برگ‌ها به ترتیب اندیس جفت می‌شوند.
    weeks = []
    for i in range(0, len(sheets), 2):
        pair = sheets[i:i + 2]
        w0 = pair[0]
        weeks.append({
            "start": w0.start_jalali,
            "exam": w0.exam_jalali,
            "stage": w0.stage_no,
            "stage_label": branding.STAGE_LABEL.get(w0.stage_no, "مرحله"),
            "sheet_indexes": [s.index for s in pair],
        })

    days_all = []
    for sh in sheets:
        plan = by_index[sh.index]
        for d in range(6):
            boxes = [b for b in plan.boxes if b["day"] == d]
            days_all.append({
                "day": d,
                "name": branding.DAY_NAMES[d],
                "iso": (sh.start_jalali if d == 0 else _shift(sh.start_jalali, d)),
                "hours": sum(b["hours"] for b in boxes),
                "tests": sum(b["tests"] for b in boxes),
                "boxes": _to_template_boxes(boxes),
                "sheet_index": sh.index,
            })

    return {
        "id": "barnameh-ye-najat",
        "title": "برنامهٔ نجات — چتر نجات",
        "special": False,
        "weeks": weeks,
        "days": days_all,
        "pages": len(sheets),
    }


def _shift(iso: str, days: int) -> str:
    import jdatetime

    d = jdatetime.date.fromisoformat(iso) + jdatetime.timedelta(days=days)
    return d.isoformat()


def _to_template_boxes(boxes: list[dict]) -> list[dict]:
    """باکس‌های برنامه → سه‌گانهٔ مجاز قالب: subject / topic / detail.

    ⚠️ دو اصلاحی که از نمونهٔ تأییدشده گرفته شد:

    ۱. **باکس‌ها متناوب‌اند، نه گروه‌بندی‌شده.** ترتیب برگ واقعی ریپو در یک روز:
       زیست‌مطالعه، ریاضی‌مطالعه، زیست‌تست، ریاضی‌تست، زیست‌تست. نسخهٔ اول
       همهٔ زیست را پشت هم می‌گذاشت و ریاضی را بعد — که با «باکس‌ها متناوب»
       در `AI_PLANNING_PLAYBOOK.md` نمی‌خواند.
    ۲. **عبارت‌های تولیدی حذف می‌شوند.** «(با صفحهٔ آغازین فصل)» و «بخش ۱ از ۶»
       مصنوعِ تقسیم خودکار من بودند؛ سند پروژه این‌ها را «عبارت تولیدی» و
       ممنوع می‌داند. بازهٔ صفحه می‌ماند، چون «شمارهٔ صفحه مکمل نام است».
    """
    out = []
    for b in _interleave(boxes):
        subject = b["subject"]
        # نام درس + پایه، از خود عنوان باکس
        if "|" in b["topic"]:
            head, rest = b["topic"].split("|", 1)
            grade = head.strip().split()[-1]
            subject = f"{b['subject']} {grade}"
            topic = _clean(rest)
        else:
            topic = _clean(b["topic"])
        if b["kind"] == "study":
            detail = "مطالعهٔ دقیق متن، شکل‌ها و قیدهای کتاب"
        else:
            detail = f"{_fa(b['tests'])} تست + تحلیل کامل همهٔ گزینه‌ها"
        out.append({
            "subject": subject,
            "topic": topic,
            "detail": detail,
            "hours": b["hours"],
            "tests": b["tests"],
        })
    return out


ARTIFACTS = [" (با صفحهٔ آغازین فصل)", "(با صفحهٔ آغازین فصل)"]


def _clean(topic: str) -> str:
    """حذف عبارت‌های تولیدی و نگه‌داشتن نام مبحث + بازهٔ صفحه."""
    t = topic
    for a in ARTIFACTS:
        t = t.replace(a, "")
    # «— بخش ۱ از ۶» و «— دور ۲» برچسب‌های تقسیم خودکارند
    for marker in ("— بخش ", "— دور "):
        if marker in t:
            t = t.split(marker)[0]
    t = t.replace(" (ادامه)", "").replace(" (بخش اول)", "").replace(" (بخش اول)", "")
    return " ".join(t.split())


def _interleave(boxes: list[dict]) -> list[dict]:
    """ترتیب برگ واقعی ریپو: مطالعه‌ها اول (به ترتیب درس)، بعد تست‌ها متناوب."""
    by_subj: dict[str, list[dict]] = {}
    for b in boxes:
        by_subj.setdefault(b["subject"], []).append(b)
    studies = [b for b in boxes if b["kind"] == "study"]
    tests = {k: [b for b in v if b["kind"] != "study"] for k, v in by_subj.items()}
    out = list(studies)
    # تست‌ها را یکی‌یکی از هر درس بردار تا متناوب شوند
    while any(tests.values()):
        for k in list(tests):
            if tests[k]:
                out.append(tests[k].pop(0))
    return out


def main() -> int:
    meta = build_meta()
    plan = meta["days"]
    w.plan = plan
    w.annual_meta = meta

    out = ROOT / "out" / "barnameh-ye-najat.docx"
    out.parent.mkdir(parents=True, exist_ok=True)

    from docx.enum.text import WD_BREAK

    weeks = len(meta["weeks"])
    for sheet in range(weeks * 2):
        if sheet:
            p = doc.add_paragraph()
            tight(p)
            p.add_run().add_break(WD_BREAK.PAGE)
        week, half = sheet // 2, sheet % 2
        branding.planner_header(w, week, half)
        gap(1)
        for day in plan[week * 6 + half * 3: week * 6 + half * 3 + 3]:
            t = grid(5, 3, "Planner Day")
            for ri, row in enumerate(t.rows):
                border(row.cells[0], "left", "C59B27")
                border(row.cells[-1], "right", "C59B27")
                if ri in [0, 4]:
                    for cell in row.cells:
                        border(cell, "top" if ri == 0 else "bottom", "C59B27")
            t.rows[0].height = Mm(7)
            head = t.cell(0, 0).merge(t.cell(0, 2))
            goal = "زیست و ریاضی" if day["day"] % 2 == 0 else "فیزیک و شیمی"
            _day_header(head, branding.day_label(meta, week, day), "اهداف: " + goal,
                        day["hours"], day["tests"])
            for row in [1, 3]:
                t.rows[row].height = Mm(31.8 if half == 0 else 25.8)
                t.rows[row + 1].height = Mm(5.5)
                for col in range(3):
                    i = ((row - 1) // 2) * 3 + col
                    fill(t.cell(row, col), t.cell(row + 1, col),
                         day["boxes"][i] if i < len(day["boxes"]) else None)
            gap(1)
        if half:
            t = grid(3, 1, "Planner Exam")
            t.rows[0].height = Mm(7)
            t.rows[1].height = Mm(20)
            t.rows[2].height = Mm(5.5)
            wk = meta["weeks"][week]
            _day_header(t.cell(0, 0), "جمعه | " + branding.jdate(wk["exam"]),
                        "آزمون تمرینی")
            text(t.cell(1, 0).paragraphs[0], "☐ درس، آزمون یا مبحث:", 8)
            p = text(t.cell(1, 0).add_paragraph(),
                     "شرکت در آزمون و تحلیل غلط‌ها و نزده‌ها؛ ثبت علت خطا و مباحث "
                     "نیازمند مرور.", 9)
            p.paragraph_format.space_before = Pt(4)
            margins(t.cell(2, 0), left=1, right=1)
            ft = local_table(t.cell(2, 0), 1, [21, 32, 15, 21, 32, 15, 32, 32])
            ft.rows[0].height = Mm(4.3)
            for label_i, field_i, label in [(0, 1, "ساعت مطالعه:"), (3, 4, "تعداد تست:"),
                                            (6, 7, "تراز / درصد آزمون:")]:
                text(ft.cell(0, label_i).paragraphs[0], label, 7)
                field(ft.cell(0, field_i))
            border(t.cell(1, 0), "bottom", "CCCCCC", 3)
            border(t.cell(2, 0), "top", "CCCCCC", 3)
            gap(1)
        foot = ("تست زیست: هر باکس ۲ ساعت با تحلیل؛ استراحت و آزمون در جمع ساعت نیست. | "
                + _fa(sheet + 1) + " / " + _fa(weeks * 2))
        text(doc.add_paragraph(), foot, 6)
        branding.footer(w)
        # شمارهٔ صفحه در گوشهٔ چپِ پایین (نمونهٔ اصلی: «۱ / ۴»)
        pg = doc.add_paragraph()
        tight(pg)
        text(pg, f"{_fa(sheet + 1)} / {_fa(weeks * 2)}", 6, align="end")

    doc.core_properties.title = meta["title"]
    doc.core_properties.subject = "برنامهٔ مطالعاتی"
    save(out)
    print(f"Built {out.relative_to(ROOT)}  ({weeks * 2} برگ)")
    return 0


def _day_header(cell, name, goal, hours=None, tests=None):
    margins(cell, top=.3, bottom=.3, left=1, right=1)
    shade(cell)
    t = local_table(cell, 1, [32, 93, 25, 12, 3, 23, 12])
    t.rows[0].height = Mm(5)
    text(t.cell(0, 0).paragraphs[0], name, 8.5, True)
    text(t.cell(0, 1).paragraphs[0], goal, 8)
    for label_i, box_i, label, value in [(2, 3, "مجموع ساعت:", hours),
                                         (5, 6, "مجموع تست:", tests)]:
        text(t.cell(0, label_i).paragraphs[0], label, 8, True)
        box = t.cell(0, box_i)
        shade(box, "FFFFFF")
        for edge in ["top", "bottom", "left", "right"]:
            border(box, edge, "775A00", 4)
        text(box.paragraphs[0], "" if value is None else _fa(value), 8, True, align="center")
    return t


if __name__ == "__main__":
    raise SystemExit(main())
