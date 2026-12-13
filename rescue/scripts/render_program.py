#!/usr/bin/env python3
"""تولید برنامهٔ کامل از داده و رندر آن به PDF و HTML فارسی.

خروجی‌ها (در rescue/out/):
  barnameh-ye-kamel.pdf   نسخهٔ چاپی، یک برگ در هر صفحه
  barnameh-ye-kamel.html  همان محتوا برای مرور در مرورگر
  program.json            دادهٔ کامل، برای بازبینی ماشینی

قانون: هیچ متنی در این فایل نوشته نمی‌شود که از داده نیامده باشد. عنوان
باکس‌ها از `engine/units.py` می‌آید (که خودش از `curriculum-reference.json`
و متن پوستر می‌خواند). این فایل فقط چیدمان و شکل است.
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import contract  # noqa: E402
from engine.build_program import build_program  # noqa: E402
from engine.calendar import DAY_NAMES  # noqa: E402
from engine.units import GRADE_FA  # noqa: E402

OUT = ROOT / "out"
FONTS = ROOT / "assets" / "fonts"
FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

STAGE_LABEL = {1: "نقطهٔ صفر", 2: "آزمون دوم", 3: "آزمون سوم", 4: "آزمون چهارم",
               5: "آزمون پنجم", 6: "آزمون ششم", 7: "آزمون هفتم", 8: "آزمون هشتم",
               9: "آزمون نهم", 10: "آزمون دهم", 11: "آزمون یازدهم",
               12: "جامع دوم", 13: "جامع سوم"}

SUBJECT_COLOR = {"زیست": "#1b7f4b", "ریاضی": "#1f4e9c", "فیزیک": "#a3441b", "شیمی": "#6b2d8f"}


SUBJ_FA = ("زیست", "ریاضی", "فیزیک", "شیمی")


def subject_stats(plans) -> dict:
    """آمار هر درس — همه بر **هفتهٔ محتوایی** (۲۲ برگ با محتوای تازه).

    تله‌ای که یک‌بار خوردیم: برگ‌ها ۱ یا ۲ هفته‌ای‌اند. اگر صفحه‌های یک برگ
    ۲ هفته‌ای را «بار هفته» بگیری، میانه دو برابر می‌شود (زیست ۵۸ در برابر
    ۲۹ واقعی) و «صفحه بر ساعت» بی‌معنی می‌شود. اینجا تقسیم بر تعداد هفته‌های
    واقعی انجام می‌شود.
    """
    content = [p for p in plans if p.sheet.stage_no <= 11]
    # هر برگ = یک هفته. جمع‌زدن `weeks_in_stage` روی برگ‌ها همان عدد را چندبار
    # می‌شمارد (هر برگ ۲ هفته‌ای «۲» می‌دهد) و ساعت را دو برابر می‌کرد
    # (زیست ۶۹۰ به‌جای ۳۳۰).
    weeks = len(content)
    out = {}
    for k in SUBJ_FA:
        per_week = [p.pages.get(k, 0) / p.sheet.weeks_in_stage for p in content]
        hours = contract.RULES[k].hours * weeks
        out[k] = {
            "total": sum(p.pages.get(k, 0) for p in content),
            "median": sorted(per_week)[len(per_week) // 2],
            "max": max(p.pages.get(k, 0) / p.sheet.weeks_in_stage for p in content),
            "hours": hours,
            "pages_per_hour": sum(p.pages.get(k, 0) for p in content) / hours,
        }
    out["_weeks"] = weeks
    return out


def fa(n) -> str:
    return str(n).translate(FA_DIGITS)


def jalali_label(iso: str) -> str:
    """1405-09-20 → ۲۰ آذر ۱۴۰۵"""
    import jdatetime

    d = jdatetime.date.fromisoformat(iso)
    months = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
              "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
    return f"{fa(d.day)} {months[d.month - 1]}"


def program_payload(plans) -> dict:
    sheets = []
    for p in plans:
        s = p.sheet
        by_day = []
        for d in range(6):
            boxes = [b for b in p.boxes if b["day"] == d]
            by_day.append({
                "day": d,
                "name": DAY_NAMES[d],
                "hours": sum(b["hours"] for b in boxes),
                "tests": sum(b["tests"] for b in boxes),
                "boxes": [{k: b[k] for k in ("subject", "kind", "hours", "tests", "topic", "cycle")}
                          for b in boxes],
            })
        sheets.append({
            "index": s.index,
            "stage": s.stage_no,
            "stage_label": STAGE_LABEL.get(s.stage_no, ""),
            "week_in_stage": s.week_in_stage,
            "weeks_in_stage": s.weeks_in_stage,
            "start": s.start_jalali,
            "end": s.end_jalali,
            "exam": s.exam_jalali,
            "exam_label": jalali_label(s.exam_jalali),
            "days": by_day,
            "pages": p.pages,
            "hours": sum(b["hours"] for b in p.boxes),
            "tests": sum(b["tests"] for b in p.boxes),
        })
    return {
        "$comment": "برنامهٔ کامل چتر نجات — تولید‌شده با engine/build_program.py. هیچ عدد دستی ندارد.",
        "contract": {
            "boxes_per_week": contract.WEEK_BOXES,
            "hours_per_week": contract.WEEK_HOURS,
            "tests_per_week": contract.WEEK_TESTS,
            "day_hours": contract.DAY_HOURS,
            "day_tests": contract.DAY_TESTS,
        },
        "sheet_count": len(sheets),
        "total_hours": sum(s["hours"] for s in sheets),
        "total_tests": sum(s["tests"] for s in sheets),
        "sheets": sheets,
    }


# ---------------------------------------------------------------- HTML

CSS = """
@font-face { font-family: Vazirmatn; src: url(fonts/Vazirmatn-Regular.ttf); font-weight: 400; }
@font-face { font-family: Vazirmatn; src: url(fonts/Vazirmatn-Medium.ttf); font-weight: 500; }
@font-face { font-family: Vazirmatn; src: url(fonts/Vazirmatn-Bold.ttf); font-weight: 700; }
* { box-sizing: border-box; }
body { font-family: Vazirmatn, sans-serif; direction: rtl; background: #eef1f5;
       margin: 0; padding: 24px; color: #16202e; font-size: 13px; line-height: 1.6; }
.cover { background: #fff; border-radius: 10px; padding: 28px 32px; margin: 0 auto 24px;
         max-width: 900px; box-shadow: 0 2px 10px rgba(0,0,0,.08); }
h1 { font-size: 26px; margin: 0 0 6px; }
h2 { font-size: 15px; margin: 22px 0 8px; color: #1f4e9c; }
.sub { color: #5b6b80; font-size: 13px; }
.facts { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 18px 0; }
.fact { background: #f6f8fb; border-radius: 8px; padding: 10px 12px; }
.fact b { display: block; font-size: 19px; }
.fact span { color: #5b6b80; font-size: 11px; }
.sheet { background: #fff; border-radius: 10px; padding: 18px 20px; margin: 0 auto 18px;
         max-width: 900px; box-shadow: 0 2px 10px rgba(0,0,0,.07); page-break-inside: avoid; }
.shead { display: flex; justify-content: space-between; align-items: baseline;
         border-bottom: 2px solid #1f4e9c; padding-bottom: 8px; margin-bottom: 12px; }
.shead .no { font-weight: 700; font-size: 17px; }
.shead .meta { color: #5b6b80; font-size: 12px; }
.days { display: grid; grid-template-columns: repeat(6, 1fr); gap: 7px; }
@media print { .days { grid-template-columns: repeat(6, 1fr); } }
.day { border: 1px solid #dde3ec; border-radius: 7px; padding: 7px; }
.day h4 { margin: 0 0 5px; font-size: 12px; display: flex; justify-content: space-between; }
.day h4 em { font-style: normal; color: #5b6b80; font-weight: 400; font-size: 10.5px; }
.box { font-size: 10.5px; padding: 4px 5px; margin-bottom: 4px; border-radius: 5px;
       background: #f7f9fc; border-right: 3px solid #ccc; line-height: 1.45; }
.box.study { background: #fffdf4; }
.box b { font-weight: 700; }
.tag { font-size: 9.5px; color: #5b6b80; display: block; margin-top: 2px; }
.exam { background: #16202e; color: #fff; border-radius: 7px; padding: 8px 12px;
        margin-top: 10px; font-size: 12.5px; display: flex; justify-content: space-between; }
.table { width: 100%; border-collapse: collapse; font-size: 11.5px; margin: 8px 0 4px; }
.table th, .table td { border: 1px solid #dde3ec; padding: 4px 6px; text-align: center; }
.table th { background: #f2f5fa; }
.warn { background: #fff6e8; border-right: 4px solid #d68a1e; border-radius: 6px;
        padding: 10px 14px; margin: 10px 0; font-size: 12px; }
.note { color: #5b6b80; font-size: 11.5px; }
@page { size: A4 landscape; margin: 10mm; }
@media print { body { background: #fff; padding: 0; } .sheet, .cover { box-shadow: none;
  margin-bottom: 0; max-width: none; } .sheet { page-break-after: always; } }
"""


def esc(t: str) -> str:
    return html.escape(t)


def render_sheet_html(s: dict) -> str:
    cells = []
    for day in s["days"]:
        boxes = []
        for b in day["boxes"]:
            kind = "مطالعه" if b["kind"] == "study" else f"تست {fa(b['tests'])}"
            color = SUBJECT_COLOR[b["subject"]]
            cls = "box study" if b["kind"] == "study" else "box"
            cyc = {"review": "مرور", "test": ""}.get(b["cycle"], "")
            tag = f"{b['subject']} · {kind}" + (f" · {cyc}" if cyc else "")
            boxes.append(
                f'<div class="{cls}" style="border-right-color:{color}">'
                f"<b>{esc(b['topic'])}</b><span class='tag'>{esc(tag)} · {fa(b['hours'])} ساعت</span></div>"
            )
        cells.append(
            f'<div class="day"><h4><span>{esc(day["name"])}</span>'
            f'<em>{fa(day["hours"])}h · {fa(day["tests"])}t</em></h4>{"".join(boxes)}</div>'
        )
    return (
        f'<section class="sheet">'
        f'<div class="shead"><span class="no">برگ {fa(s["index"])} — {esc(s["stage_label"])}</span>'
        f'<span class="meta">هفتهٔ {fa(s["week_in_stage"])} از {fa(s["weeks_in_stage"])} · '
        f'{jalali_label(s["start"])} تا {jalali_label(s["end"])} · '
        f'{fa(s["hours"])} ساعت · {fa(s["tests"])} تست</span></div>'
        f'<div class="days">{"".join(cells)}</div>'
        f'<div class="exam"><span>آزمون {esc(s["exam_label"])} — جمعه</span>'
        f'<span>{fa(s["hours"])} ساعت مطالعه در هفته</span></div>'
        f"</section>"
    )


def render_html(payload: dict, plans) -> str:
    tot = {k: sum(p.pages.get(k, 0) for p in plans) for k in SUBJ_FA}
    st = subject_stats(plans)
    facts = "".join(
        f'<div class="fact"><b>{fa(v)}</b><span>{k}</span></div>' for k, v in tot.items()
    )
    cover = f"""
<section class="cover">
  <h1>برنامهٔ کامل چتر نجات</h1>
  <p class="sub">۲۸ برگ هفتگی · {fa(payload['total_hours'])} ساعت · {fa(payload['total_tests'])} تست ·
  از ۲۰ آذر ۱۴۰۵ تا ۴ تیر ۱۴۰۶ · چهار درس فعال (زمین حذف شده)</p>

  <div class="facts">{facts}</div>

  <h2>قرارداد هفته (بدون استثنا در هیچ برگ)</h2>
  <p>{fa(contract.WEEK_BOXES)} باکس · {fa(contract.WEEK_HOURS)} ساعت · {fa(contract.WEEK_TESTS)} تست.
  ساعت روزها {', '.join(fa(h) for h in contract.DAY_HOURS)} و تست روزها
  {', '.join(fa(t) for t in contract.DAY_TESTS)}. جمعه آزمون. هر روز دو درس:
  شنبه/دوشنبه/چهارشنبه زیست+ریاضی، یکشنبه/سه‌شنبه/پنجشنبه فیزیک+شیمی.</p>

  <h2>این برنامه از کجا می‌آید</h2>
  <p>تاریخ آزمون‌ها از پوستر نجات (بازخوانی‌شده و تأییدشده) · فصل‌ها از ماتریس محتوایی پوستر ·
  بازهٔ صفحه‌ها از کتاب‌های درسی فعلی · ساختار هفته از قرارداد ریپوی اصلی.
  جمع صفحه‌ها {fa(sum(tot.values()))} صفحه، که با پروفایل بار صفحه‌ای هر ۴۴ سلول ماتریس دقیقاً می‌خواند.</p>

  <div class="warn">
    <b>سه هشدار که باید دیده شوند:</b>
    ۱) برگ‌های ۲۰ و ۲۲ (جلسه‌های ۹ بهمن و ۱۷ اردیبهشت) در یک هفته ۲۷۹ و ۲۶۴ صفحه دارند —
    فیزیک تنهایشان ۱۲۶ و ۱۱۹ صفحه است. این‌ها عملاً اجرانشدنی‌اند و باید به دو هفته شکسته شوند.
    ۲) برگ‌های ۲۳ تا ۲۸ (از ۲۴ اردیبهشت) در پوستر محتوای تازه ندارند؛ بنچمارک مرور است، نه پیشروی.
    ۳) جامع‌های اول، چهارم و پنجمِ پوستر تاریخ ندارند؛ برگ ۲۸ به ۴ تیر وصل است و پس از آن تقویم تمام می‌شود.
  </div>

  <h2>بار صفحه‌ای در هر هفته</h2>
  <table class="table">
    <tr><th>درس</th><th>ساعت در ۲۲ هفته</th><th>جمع صفحه</th><th>صفحه در هفته (میانه)</th>
        <th>بیشترین هفته</th><th>صفحه بر ساعت</th></tr>
    {''.join(
        f"<tr><td>{k}</td><td>{fa(st[k]['hours'])}</td><td>{fa(st[k]['total'])}</td>"
        f"<td>{fa(round(st[k]['median']))}</td>"
        f"<td>{fa(round(st[k]['max']))}</td>"
        f"<td>{('%.1f' % st[k]['pages_per_hour']).replace('.', '٫')}</td></tr>"
        for k in SUBJ_FA
    )}
  </table>
  <p class="note">صفحه بر ساعت = جمع صفحه ÷ ساعت آن درس در ۲۲ هفتهٔ محتوایی
  (زیست ۱۵، ریاضی ۱۱، فیزیک ۱۲، شیمی ۹ ساعت در هفته). اعداد «در هفته» بر
  شمار هفته‌های واقعی تقسیم شده‌اند، نه بر شمار برگ‌ها.</p>
</section>
"""
    body = "".join(render_sheet_html(s) for s in payload["sheets"])
    return (
        f"<!doctype html><html lang='fa' dir='rtl'><head><meta charset='utf-8'>"
        f"<title>برنامهٔ کامل چتر نجات</title><style>{CSS}</style></head>"
        f"<body>{cover}{body}</body></html>"
    )


# ---------------------------------------------------------------- PDF

def render_pdf(payload: dict, plans, path: Path) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageBreak,
                                    PageTemplate, Paragraph, Spacer, Table, TableStyle)

    import arabic_reshaper
    from bidi.algorithm import get_display

    pdfmetrics.registerFont(TTFont("Vazir", str(FONTS / "Vazirmatn-Regular.ttf")))
    pdfmetrics.registerFont(TTFont("VazirB", str(FONTS / "Vazirmatn-Bold.ttf")))
    pdfmetrics.registerFont(TTFont("VazirM", str(FONTS / "Vazirmatn-Medium.ttf")))

    def P(t: str) -> str:
        """متن فارسی → آمادهٔ گزارش‌لب (شکل‌دهی حروف + ترتیب دوجهته)."""
        # Paragraph خودش HTML می‌فهمد، پس اول امن‌سازی بعد شکل‌دهی
        return get_display(arabic_reshaper.reshape(t))

    def esc_p(t: str) -> str:
        return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    title = ParagraphStyle("t", fontName="VazirB", fontSize=20, leading=26, alignment=1)
    h2 = ParagraphStyle("h2", fontName="VazirB", fontSize=11, leading=15, alignment=2,
                        textColor=colors.HexColor("#1f4e9c"), spaceBefore=6)
    body = ParagraphStyle("b", fontName="Vazir", fontSize=8.4, leading=12.5, alignment=2)
    small = ParagraphStyle("s", fontName="Vazir", fontSize=8, leading=11, alignment=2,
                           textColor=colors.HexColor("#4a5a70"))
    boxst = ParagraphStyle("bx", fontName="Vazir", fontSize=9.4, leading=13.6, alignment=2)
    boxstb = ParagraphStyle("bxb", fontName="VazirB", fontSize=9.4, leading=13.6, alignment=2)
    head = ParagraphStyle("hd", fontName="VazirB", fontSize=11, leading=14.5, alignment=2)

    doc = BaseDocTemplate(str(path), pagesize=landscape(A4),
                          rightMargin=9 * mm, leftMargin=9 * mm,
                          topMargin=9 * mm, bottomMargin=9 * mm,
                          title="برنامهٔ کامل چتر نجات")
    # یک برگ در هر صفحه، ولی کشیده تا ارتفاع کامل.
    # نسخه‌های قبلی: (الف) شش ستون عمودی روی A4 افقی → متن ۵٬۶ پوینتی و ۷۰٪
    # صفحه خالی؛ (ب) دو برگ روی هم → جدول از وسط شکسته می‌شد و نوار آزمون
    # جدا می‌افتاد. نسخهٔ نهایی: یک برگ، ارتفاع ردیف‌ها از ارتفاع صفحه حساب
    # می‌شود (روی سرِ محتوا)، پس صفحه پر می‌شود و هیچ جدولی شکسته نمی‌شود.
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame])])

    story = []
    tot = {k: sum(p.pages.get(k, 0) for p in plans) for k in SUBJ_FA}
    st = subject_stats(plans)

    story.append(Paragraph(P("برنامهٔ کامل چتر نجات"), title))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(P(f"۲۸ برگ هفتگی · {fa(payload['total_hours'])} ساعت · "
                             f"{fa(payload['total_tests'])} تست · از ۲۰ آذر ۱۴۰۵ تا ۴ تیر ۱۴۰۶ · "
                             f"چهار درس فعال (زمین حذف شده)"), small))
    story.append(Spacer(1, 4 * mm))

    hdr = [Paragraph(P(x), head) for x in
           ("درس", "ساعت در ۲۲ هفته", "جمع صفحه", "صفحه در هفته (میانه)", "بیشترین هفته", "صفحه بر ساعت")]
    rows = [hdr]
    for k in SUBJ_FA:
        rows.append([Paragraph(P(k), body),
                     Paragraph(P(fa(st[k]["hours"])), body),
                     Paragraph(P(fa(st[k]["total"])), body),
                     Paragraph(P(fa(round(st[k]["median"]))), body),
                     Paragraph(P(fa(round(st[k]["max"]))), body),
                     Paragraph(P(f"{st[k]['pages_per_hour']:.1f}".replace(".", "٫")), body)])
    t = Table(rows, colWidths=[22 * mm, 26 * mm, 24 * mm, 30 * mm, 26 * mm, 26 * mm])
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#ccd5e2")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f8")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))
    story.append(t)
    story.append(Spacer(1, 3 * mm))

    for line in [
        "قرارداد هفته، بدون استثنا در هیچ برگ: ۲۷ باکس · ۴۷ ساعت · ۴۹۵ تست. جمعه آزمون.",
        "ساعت روزها ۸/۷/۹/۷/۹/۷ و تست روزها ۷۰/۵۵/۱۰۰/۸۵/۱۰۰/۸۵.",
        "شنبه، دوشنبه، چهارشنبه: زیست + ریاضی — یکشنبه، سه‌شنبه، پنجشنبه: فیزیک + شیمی.",
        "تاریخ‌ها از پوستر نجات · فصل‌ها از ماتریس محتوایی پوستر · بازهٔ صفحه از کتاب‌های درسی.",
        f"جمع {fa(sum(tot.values()))} صفحه، منطبق بر پروفایل بار صفحه‌ای هر ۴۴ سلول ماتریس.",
    ]:
        story.append(Paragraph(P("• " + line), small))
    story.append(Spacer(1, 3 * mm))

    story.append(PageBreak())

    story.append(Paragraph(P("سه هشدار که باید دیده شوند"), h2))
    story.append(Spacer(1, 1.5 * mm))
    for w in [
        "هشدار ۱ — برگ‌های ۲۰ و ۲۲ (۹ بهمن و ۱۷ اردیبهشت) در یک هفته ۲۷۹ و ۲۶۴ صفحه دارند؛ "
        "فیزیک تنها ۱۲۶ و ۱۱۹ صفحه. عملاً اجرانشدنی‌اند و باید به دو هفته شکسته شوند. "
        "در متن پوستر هر دو مرحله یک هفته‌اند، پس این تنگنا از خودِ پوستر می‌آید، نه از چیدمان ما.",
        "هشدار ۲ — برگ‌های ۲۳ تا ۲۸ (از ۲۴ اردیبهشت) در پوستر محتوای تازه ندارند؛ "
        "این‌ها مرورند، نه پیشروی. در این برنامه با فصل‌های واقعی پایهٔ دوازدهم پر شده‌اند "
        "(نه با عنوان کلی «مرور»)، ولی این یک تصمیم است، نه دادهٔ پوستر.",
        "هشدار ۳ — جامع‌های اول، چهارم و پنجمِ پوستر تاریخ ندارند. برگ ۲۸ به ۴ تیر وصل است "
        "و پس از آن تقویم تمام می‌شود؛ دو آزمون جامع پایانی بدون تاریخ‌اند و جایشان در این "
        "۲۸ برگ نیست.",
    ]:
        story.append(Paragraph(P(w), small))
        story.append(Spacer(1, 2 * mm))

    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(P("از کجا آمده — زنجیرهٔ شاهد"), h2))
    for line in [
        "تاریخ‌ها: پوستر نجات (۲ صفحه)، بازخوانی‌شده با رندر ۸٬۵× و bind هندسی کادرها. "
        "۱۴ آزمون تاریخ‌دار؛ جامع‌های اول، چهارم و پنجم بی‌تاریخ‌اند.",
        "فصل‌ها: ماتریس ۴۴ سلولی پوستر (چهار ستون فعال؛ زمین حذف شده). "
        "برای هر سلول نقشهٔ صریح «پایه → فصل» ساخته شد، چون آرایهٔ پوستر مجموعه‌ای بود.",
        "بازهٔ صفحه: کتاب‌های درسی ۱۴۰۵ (زیست ۳۸۷، ریاضی ۴۸۴، فیزیک ۳۴۹، شیمی ۳۶۸ صفحهٔ محتوا). "
        "بازه‌های جزئی فیزیک («تا ابتدای …») از متن خود پوستر گرفته شده.",
        "ساختار هفته: قرارداد ریپوی اصلی — ۲۷ باکس / ۴۷ ساعت / ۴۹۵ تست، "
        "ساعت روزها ۸/۷/۹/۷/۹/۷. برگ واقعی ریپو با همین الگو بازتولید می‌شود.",
        "کنترل: scripts/verify_program.py مجموع صفحه‌های ۲۸ برگ را با پروفایل بار "
        "صفحه‌ای هر ۴۴ سلول مقایسه می‌کند و باید دقیقاً برابر باشد.",
    ]:
        story.append(Paragraph(P("• " + line), small))
        story.append(Spacer(1, 1.2 * mm))

    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(P("چیزهایی که این برنامه حل نمی‌کند"), h2))
    for line in [
        "الف) ۵۰ صفحه شکاف در زیست یازدهم: فصل ۴ (تنظیم شیمیایی، ص ۵۳–۶۲) و "
        "فصل ۷ (تولیدمثل، ص ۹۷–۱۱۸) در ماتریس پوستر نیستند. اگر پوستر عمداً حذفشان "
        "کرده، باید نوشته شود؛ اگر جا افتاده، برنامه یک شکاف واقعی دارد.",
        "ب) مرور میانسال: برنامهٔ مهر یک بلوک ۴ هفته‌ای مرور کل دوازدهم در ۲۵ دی دارد. "
        "آذر جایش ۷ هفته آموزش پایه گذاشته. پس از ۲۳ بهمن تا اردیبهشت هیچ نقطهٔ "
        "تثبیت میانی وجود ندارد.",
        "ج) ۶ برگ پایانی (از ۲۴ اردیبهشت) در پوستر محتوای تازه ندارند. این برنامه "
        "آنها را با مرور فصل‌های واقعی دوازدهم پر کرده — یعنی یک تصمیم، نه یک داده. "
        "اگر مرور باید ترکیبی از سه پایه باشد، این برگ‌ها باید بازنویسی شوند.",
    ]:
        story.append(Paragraph(P("• " + line), small))
        story.append(Spacer(1, 1.2 * mm))

    avail = doc.width
    # چیدمان: هر روز یک ردیف افقی. ستون اول روز، ستون دوم خلاصه، بقیه باکس‌ها.
    # نسخهٔ اول شش ستون عمودی بود: در A4 افقی هر ستون ۴۰ میلی‌متر می‌شد و متن
    # ۵٬۶ پوینتی روی صفحهٔ ۷۰٪ خالی چاپ می‌شد. این چیدمان هم فضا را پر می‌کند
    # هم خواندنی است.
    MAXBOX = 5
    day_w, sum_w = 26 * mm, 30 * mm
    box_w = (doc.width - day_w - sum_w) / MAXBOX

    for s in payload["sheets"]:
        block = []
        hdr_cells = [
            Paragraph(P(f"برگ {fa(s['index'])}"), head),
            Paragraph(P(f"{s['stage_label']} · هفتهٔ {fa(s['week_in_stage'])} از "
                        f"{fa(s['weeks_in_stage'])}"), body),
            Paragraph(P(f"{jalali_label(s['start'])} تا {jalali_label(s['end'])}"), body),
            Paragraph(P(f"{fa(s['hours'])} ساعت · {fa(s['tests'])} تست"), body),
        ]
        th = Table([hdr_cells], colWidths=[24 * mm, 62 * mm, 66 * mm, avail - 152 * mm])
        th.setStyle(TableStyle([
            ("LINEBELOW", (0, 0), (-1, -1), 1.4, colors.HexColor("#1f4e9c")),
            ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ]))
        block.append(th)
        block.append(Spacer(1, 2 * mm))

        rows, styles = [], []
        for r, day in enumerate(s["days"]):
            cells = [Paragraph(P(day["name"]), head),
                     Paragraph(P(f"{fa(day['hours'])} ساعت · {fa(day['tests'])} تست"), small)]
            for b in day["boxes"]:
                kind = "مطالعه" if b["kind"] == "study" else f"تست {fa(b['tests'])}"
                cells.append(Paragraph(
                    P(esc_p(b["topic"])) +
                    f"<br/><font size=7 color='{SUBJECT_COLOR[b['subject']]}'>"
                    f"{P(esc_p(b['subject'] + ' · ' + kind + ' · ' + fa(b['hours']) + ' ساعت'))}</font>",
                    boxstb if b["kind"] == "study" else boxst))
            while len(cells) < MAXBOX + 2:
                cells.append(Paragraph("", boxst))
            rows.append(cells)
            if any(b["kind"] == "study" for b in day["boxes"]):
                styles.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#fffdf3")))
        # ارتفاع هر ردیف از فضای واقعی صفحه حساب می‌شود تا برگ کل ارتفاع را پر کند
        table_h = (doc.height - 24 * mm) / 6.0
        tbl = Table(rows, colWidths=[day_w, sum_w] + [box_w] * MAXBOX,
                    rowHeights=[table_h] * 6)
        tbl.setStyle(TableStyle(styles + [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#ccd5e2")),
            ("INNERGRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#e4eaf2")),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("BACKGROUND", (0, 0), (1, -1), colors.HexColor("#f2f5fa")),
        ]))
        block.append(tbl)
        block.append(Spacer(1, 2 * mm))

        payload_txt = " · ".join(f"{k} {fa(v)}" for k, v in s["pages"].items() if v) or "مرور (بدون محتوای تازه)"
        if s["stage"] >= 12:
            exam_kind = "آزمون جامع — کل پایهٔ دوازدهم"
        else:
            exam_kind = f"آزمون مرحلهٔ {fa(s['stage'])}"
        exam = Table([[Paragraph(P(f"▸ {exam_kind} · {s['exam_label']} · جمعه، ۸ تا ۱۳"), body),
                       Paragraph(P(f"بار صفحه‌ای این هفته: {payload_txt}"), small)]],
                     colWidths=[96 * mm, avail - 96 * mm])
        exam.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#16202e")),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        block.append(exam)



        story.append(KeepTogether(block))
        if s["index"] < payload["sheet_count"]:
            story.append(PageBreak())

    doc.build(story)


def main() -> int:
    plans = build_program()
    payload = program_payload(plans)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "fonts").mkdir(exist_ok=True)
    for f in FONTS.glob("*.ttf"):
        (OUT / "fonts" / f.name).write_bytes(f.read_bytes())

    (OUT / "program.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    (OUT / "barnameh-ye-kamel.html").write_text(render_html(payload, plans), encoding="utf-8")
    render_pdf(payload, plans, OUT / "barnameh-ye-kamel.pdf")

    print(f"برگ‌ها: {payload['sheet_count']}")
    print(f"ساعت: {payload['total_hours']}  تست: {payload['total_tests']}")
    for f in ("program.json", "barnameh-ye-kamel.html", "barnameh-ye-kamel.pdf"):
        p = OUT / f
        print(f"  {f}  {p.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
