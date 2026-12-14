"""قالب رسمی رتبه‌لند — برند، سربرگ، پانوشت و نقاط اتصال به داده.

این فایل عمداً **جدا** از `word_layout.py` است. آن فایل موتور چیدمان قالب
تأییدشده است و نباید دست بخورد؛ اینجا فقط سه چیز قابل تغییر دارد:

  ۱. برند: نام مؤسسه، شعار، لوگو، آیکون‌های شبکهٔ اجتماعی (پیکسل‌به‌پیکسل از ریپوی اصلی)
  ۲. `week_label(meta, week)`  → برچهفتهٔ «هفته: … | …»
  ۳. `date_range(meta, week)`  → بازهٔ تاریخ «تاریخ: …»

هر چیز دیگری (اندازهٔ جدول‌ها، رنگ‌ها، حاشیه‌ها، متن پانوشت، ساختار کارت آزمون)
همان چیزی است که در نمونهٔ تأییدشده `stitch-14/plan-1-aban-1405.docx` هست.
"""
from __future__ import annotations

from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml.ns import qn
from docx.shared import Mm, Pt

INSTITUTE = "موسسه مشاوره کنکور رتبه لند"
TAGLINE = "آکادمی مشاوره تخصصی کنکور رتبه لند - برنامه پایش اختصاصی"
GOLD = "C59B27"
CREAM = "FCF9EE"
GOLD_DARK = "B88D1D"

DAY_NAMES = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه"]

# نام مرحله‌ها — از پوستر (docs/01). برچسب برگ، نه توضیح فنی.
STAGE_LABEL = {1: "نقطهٔ صفر", 2: "آزمون دوم", 3: "آزمون سوم", 4: "آزمون چهارم",
               5: "آزمون پنجم", 6: "آزمون ششم", 7: "آزمون هفتم", 8: "آزمون هشتم",
               9: "آزمون نهم", 10: "آزمون دهم", 11: "آزمون یازدهم",
               12: "جامع دوم", 13: "جامع سوم"}
MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
          "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]


def jdate(iso: str) -> str:
    """1405-09-20 → «۲۰ آذر»"""
    from docx.shared import Mm  # noqa: F401  (keep import graph identical)
    y, m, d = (int(x) for x in iso.split("-"))
    return f"{w_fa(d)} {MONTHS[m - 1]}"


def w_fa(x) -> str:
    return str(x).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def week_label(meta: dict, week: int) -> str:
    """برچسب سمت راست سربرگ: شمارهٔ هفته + شمارهٔ برگ درون هفته.

    نمونهٔ اصلی: «هفته: ۱ ـ دوازدهم». ما هفته را بر اساس **مرحله** می‌نویسیم،
    چون برنامهٔ نجات برچهفته‌های آزمون تقسیم شده، نه بر ماه.
    """
    w = meta["weeks"][week]
    return f"هفته: {w_fa(week + 1)} ـ {w['stage_label']}"


def date_range(meta: dict, week: int) -> str:
    """بازهٔ تاریخ هفته، از تاریخ‌های واقعی برگ (شنبه تا جمعه)."""
    w = meta["weeks"][week]
    return f"تاریخ: {jdate(w['start'])} تا {jdate(w['exam'])}"


def day_label(meta: dict, week: int, day: dict) -> str:
    return f"{day['name']} | {jdate(day['iso'])}"


# ---------------------------------------------------------------- برند

def header(w, style, title, subtitle, week, date, planner=False):
    """نسخهٔ سربرگ عمومی (برای گزارش‌های دانش‌آموز)."""
    widths = [16, 103, 31, 52] if planner else [16, 112, 31, 39]
    h = w.grid(2 if planner else 1, 4, style, widths)
    h.rows[0].height = Mm(18)
    for c in h.rows[0].cells:
        c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        for edge in ["top", "left", "right"]:
            w.border(c, edge, val="nil")
        w.border(c, "bottom", GOLD, 8)
    p = h.cell(0, 0).paragraphs[0]
    p.paragraph_format.line_spacing = 1.0
    p.add_run().add_picture(str(w.BASE / "assets" / "brand" / "rotbeland-logo.png"), width=Mm(13))
    c = h.cell(0, 1)
    w.text(c.paragraphs[0], INSTITUTE, 8, True)
    w.text(c.add_paragraph(), title, 11.5, True)
    if subtitle:
        w.text(c.add_paragraph(), subtitle, 7.5, True)
    w.text(h.cell(0, 2).paragraphs[0], week, 8)
    w.text(h.cell(0, 3).paragraphs[0], date, 8)
    return h


def social(w, cell, report=False):
    p = cell.paragraphs[0]
    p.paragraph_format.line_spacing = Pt(12)
    p._p.get_or_add_pPr().append(w.el("bidi", val="0"))
    for name in ["telegram", "instagram"]:
        p.add_run().add_picture(str(w.BASE / "assets" / "brand" / f"{name}.png"), width=Mm(3))
        r = p.add_run(" " + ("@" if report else "") + "Rotbelands   ")
        r.font.name = w.FONT
        r.font.size = Pt(8)
        rp = r._r.get_or_add_rPr()
        rp.append(w.el("rtl", val="0"))
        for k in ["ascii", "hAnsi", "eastAsia", "cs"]:
            rp.rFonts.set(qn("w:" + k), w.FONT)


def footer(w, report=False, part=1):
    """پانوشت تأییدشده: جملهٔ انگیزشی + آیکون‌ها و آی‌دی‌ها."""
    widths = ([70, 128] if part == 1 else [110, 65, 23]) if report else [112, 90]
    t = w.grid(1, len(widths), "Report Header" if report else "Planner Header", widths)
    t.rows[0].height = Mm(5)
    for c in t.rows[0].cells:
        for edge in ["bottom", "left", "right"]:
            w.border(c, edge, val="nil")
        w.border(c, "top", GOLD, 4)
        c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    if report:
        social(w, t.cell(0, 0 if part == 1 else 1), True)
        w.text(t.cell(0, 1 if part == 1 else 0).paragraphs[0], TAGLINE, 6.5)
        if part == 2:
            w.text(t.cell(0, 2).paragraphs[0], "برگ ۲ از ۲", 6.5)
    else:
        w.text(t.cell(0, 0).paragraphs[0], "«موفقیت استمرار روزانه در کارهای کوچک است»", 7)
        social(w, t.cell(0, 1))


def planner_header(w, week, half):
    """سربرگ تأییدشده: لوگو، نام مؤسسه، عنوان، برچهٔ برگ، هفته و تاریخ."""
    h = w.grid(1, 3, "Planner Header", [15, 108, 79])
    h.rows[0].height = Mm(17)
    for c in h.rows[0].cells:
        w.margins(c, left=.5, right=.5)
        c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        for edge in ["top", "left", "right"]:
            w.border(c, edge, val="nil")
        w.border(c, "bottom", GOLD, 6)
    p = h.cell(0, 0).paragraphs[0]
    p.paragraph_format.line_spacing = 1.0
    p.add_run().add_picture(str(w.BASE / "assets" / "brand" / "rotbeland-logo.png"), width=Mm(13))

    c = h.cell(0, 1)
    w.text(c.paragraphs[0], INSTITUTE, 8, True)
    title = w.local_table(c, 1, [57, 49])
    title.rows[0].height = Mm(7)
    c.paragraphs[0].paragraph_format.line_spacing = Pt(11)
    for run in c.paragraphs[0].runs:
        run.font.size = Pt(8)
    w.text(title.cell(0, 0).paragraphs[0], "برنامه‌ریزی هفتگی", 12, True)
    badge = title.cell(0, 1)
    w.shade(badge, CREAM)
    for edge in ["top", "bottom", "left", "right"]:
        w.border(badge, edge, GOLD_DARK, 4)
    w.text(badge.paragraphs[0],
           ["برگ اول: شنبه تا دوشنبه", "برگ دوم: سه‌شنبه تا جمعه"][half], 7.5, True, align="center")

    m = w.annual_meta
    dates = w.local_table(h.cell(0, 2), 1, [28, 2, 47])
    dates.rows[0].height = Mm(7)
    for col, value in [(0, week_label(m, week)), (2, date_range(m, week))]:
        cell = dates.cell(0, col)
        w.shade(cell, CREAM)
        w.text(cell.paragraphs[0], value, 8, align="center")
    return h
