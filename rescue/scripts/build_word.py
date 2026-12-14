"""ساخت فایل‌های Word — **یک فایل برای هر آزمون** (نه یک سندِ یکپارچه).

قالب، چیدمان، رنگ‌ها، لوگو و پانوشت از `template/word_layout.py` و
`template/branding.py` می‌آید — همان موتور نمونهٔ تأییدشدهٔ Stitch-14،
دست‌نخورده. این فایل فقط **داده** را عوض می‌کند:

  * ورودی: `rescue/data/program.json` (خروجی build_program.py)
  * خروجی: یک `.docx` برای هر آزمون، با همان شکلِ ریپو:
        برنامه تحصیلی/<ماه>/<تاریخ آزمون>/برنامه آزمون <تاریخ> <سال>.docx
        برنامه تحصیلی/تاریخ اعلام‌نشده/<نام آزمون>/… - بدون تاریخ.docx
  * هر هفته = ۲ برگ؛ پس آزمونِ ۲ هفته‌ای = ۴ برگ (همان نمونهٔ تأییدشده).

چیزی که هرگز نوشته نمی‌شود (طبق راهنمای پروژه): نام «ماز»، شمار حجم/تعداد
صفحه، توضیح چاپ، عبارت تولیدی مثل «(با صفحهٔ آغازین فصل)»، عنوانِ عددیِ صرف،
تاریخِ ساختگی، و صفحهٔ مقدمهٔ فنی.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "template"))
sys.path.insert(0, str(ROOT))

import word_layout as w                      # موتور قالب — دست‌نخورده
from word_layout import (Mm, Pt, gap, tight, grid, border, shade, text,
                         fill, local_table, field, margins, save)
import branding

w.BASE = ROOT                                # برند و فونت از rescue/assets/

PROGRAM = json.loads((ROOT / "data" / "program.json").read_text(encoding="utf-8"))
OUT_ROOT = ROOT / "برنامه تحصیلی"
FA = branding.w_fa

# ---------------------------------------------------------------- سند تازه
def fresh_doc():
    """هر فایل خروجی یک سندِ تازه می‌خواهد؛ همان راه‌اندازیِ خودِ قالب."""
    from docx import Document
    from docx.enum.style import WD_STYLE_TYPE
    from docx.oxml.ns import qn
    from docx.shared import Pt as _Pt

    w.doc = Document()
    w.sec = w.doc.sections[0]
    sec = w.sec
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.top_margin = sec.bottom_margin = Mm(4)
    sec.left_margin = sec.right_margin = Mm(4)
    sec.footer_distance = Mm(1)
    normal = w.doc.styles["Normal"]
    normal.font.name = w.FONT
    normal.font.size = _Pt(9)
    nf = normal.paragraph_format
    nf.space_before = nf.space_after = _Pt(0)
    nf.line_spacing = 13
    nf.widow_control = False
    rp = normal.element.get_or_add_rPr()
    fonts = rp.find(qn("w:rFonts"))
    for key in list(fonts.attrib):
        if "Theme" in key:
            del fonts.attrib[key]
    for key in ["ascii", "hAnsi", "eastAsia", "cs"]:
        fonts.set(qn("w:" + key), w.FONT)
    from word_layout import el
    rp.append(el("szCs", val=18))
    rp.append(el("lang", val="fa-IR", bidi="fa-IR"))
    settings = w.doc.settings.element
    compat = settings.find(qn("w:compat"))
    if compat is not None:
        for setting in compat.findall(qn("w:compatSetting")):
            if setting.get(qn("w:name")) == "compatibilityMode":
                setting.set(qn("w:val"), "15")
    for name in ["Planner Header", "Planner Day", "Planner Exam"]:
        w.doc.styles.add_style(name, WD_STYLE_TYPE.TABLE)


# ---------------------------------------------------------------- مسیر خروج
def out_path(item: dict) -> Path:
    if item["date"]:
        y, m, d = (int(x) for x in item["date"].split("-"))
        month = branding.MONTHS[m - 1]
        # شمارهٔ پوشه در ریپو تقویمِ تحصیلی است: مهر = ۰۱ … شهریور = ۱۲
        school = m + 6 if m <= 6 else m - 6
        folder = OUT_ROOT / f"{FA(f'{school:02d}')} - {month}" / f"{FA(d)} {month}"
        name = f"برنامه آزمون {FA(d)} {month} {FA(y)}.docx"
        return folder / name
    label = item["label"]
    folder = OUT_ROOT / "تاریخ اعلام‌نشده" / label
    return folder / f"فایل برآیندی {label} - بدون تاریخ.docx"


# ---------------------------------------------------------------- دادهٔ قالب
def stage_label(item: dict) -> str:
    return branding.STAGE_LABEL.get(item["stage"], item["label"])


def build_meta(item: dict) -> dict:
    """برگ‌ها را به ساختارِ هفته → روز → باکسِ قالب تبدیل می‌کند."""
    weeks = []
    for wi, wm in enumerate(item.get("week_meta") or []):
        weeks.append({
            "stage_label": stage_label(item),
            "start": (item["start"] and _week_start(item, wi)),
            "exam": item["date"],
            "meta": wm,
            "undated": item.get("undated", False),
        })
    if not weeks:                      # مرحلهٔ ۱: برگِ آزمون، بدون پنجرهٔ مطالعه
        weeks.append({"stage_label": stage_label(item),
                      "start": item["date"], "exam": item["date"],
                      "meta": {"label": "نقطهٔ صفر", "friday": item["label"],
                               "date_range": item["label"]},
                      "undated": False, "zero": True})
    return {"id": item["label"], "title": f"برنامه آزمون {item['label']}",
            "weeks": weeks, "days": item["days"], "undated": item.get("undated", False),
            "item": item}


def _week_start(item: dict, wi: int):
    import jdatetime
    d = jdatetime.date.fromisoformat(item["start"]) + jdatetime.timedelta(days=7 * wi)
    return d.isoformat()


# ---------------------------------------------------------------- برچسب‌ها
_ORIG = (branding.week_label, branding.date_range, branding.day_label)


def apply_labels(meta: dict):
    """آزمون‌های بدون تاریخ نباید تاریخِ ساختگی ببینند — برچسب نسبی می‌گیرند."""
    if meta["weeks"][0].get("zero"):
        # مرحلهٔ ۱ فقط یک تاریخ دارد؛ «تا» معنا ندارد.
        def date_range(m, week):
            return "تاریخ آزمون: " + branding.jdate(m["weeks"][week]["exam"])
        branding.date_range = date_range
        branding.week_label, branding.day_label = _ORIG[0], _ORIG[2]
        return
    if meta["undated"]:
        item = meta["item"]

        def week_label(m, week):
            return f"هفتهٔ نسبی {FA(week + 1)} ـ {item['label']}"

        def date_range(m, week):
            return m["weeks"][week]["meta"].get("date_range", "تاریخ اعلام نشده")

        def day_label(m, week, day):
            return f"{day['name']} | هفتهٔ نسبی {FA(week + 1)}"

        branding.week_label, branding.date_range, branding.day_label = \
            week_label, date_range, day_label
    else:
        branding.week_label, branding.date_range, branding.day_label = _ORIG


# ---------------------------------------------------------------- روز و آزمون
def day_header(cell, name, goal, hours=None, tests=None):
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
        text(box.paragraphs[0], "" if value is None else FA(value), 8, True,
             align="center")
    return t


def render_day(meta, week, day, half):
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
    day_header(head, branding.day_label(meta, week, day), "اهداف: " + goal,
               day["hours"], day["tests"])
    for row in [1, 3]:
        t.rows[row].height = Mm(31.8 if half == 0 else 25.8)
        t.rows[row + 1].height = Mm(5.5)
        for col in range(3):
            i = ((row - 1) // 2) * 3 + col
            fill(t.cell(row, col), t.cell(row + 1, col),
                 day["boxes"][i] if i < len(day["boxes"]) else None)
    gap(1)


def identity_row(meta):
    """ردیفِ هویت و هدف — عیناً در نمونهٔ تأییدشده (plan-1-aban-1405) هست:

        نام داوطلب: ___ | رشته / پایه: تجربی / دوازدهم | مشاور: ___
        | هدف ساعت: ۴۷* | هدف تست: ۴۹۵

    قبلاً رندر نمی‌شد و صفحه «شلخته» به نظر می‌رسید. هدف ۴۷ ساعت و ۴۹۵ تست
    همان قراردادِ هفتگیِ خود برنامه است (۸+۷+۹+۷+۹+۷ و ۷۰+۵۵+۱۰۰+۸۵+۱۰۰+۸۵).
    """
    zero = not (meta.get("weeks") or [])
    t = grid(1, 5, "Planner Header", [46, 60, 34, 31, 31])
    t.rows[0].height = Mm(5.5)
    for c in t.rows[0].cells:
        c.vertical_alignment = w.WD_CELL_VERTICAL_ALIGNMENT.CENTER
        margins(c, left=1, right=1)
        for edge in ("top", "left", "right"):
            border(c, edge, val="nil")
        border(c, "bottom", "DDDDDD", 3)
    vals = ["نام داوطلب:", "رشته / پایه: تجربی / دهم تا دوازدهم", "مشاور:",
            "هدف ساعت: " + ("—" if zero else "۴۷*"),
            "هدف تست: " + ("—" if zero else "۴۹۵")]
    for i, v in enumerate(vals):
        text(t.cell(0, i).paragraphs[0], v, 7.5, bold=(i >= 3))
    return t


def render_exam_card(meta, week):
    t = grid(3, 1, "Planner Exam")
    t.rows[0].height = Mm(7)
    t.rows[1].height = Mm(20)
    t.rows[2].height = Mm(5.5)
    wmeta = meta["weeks"][week]["meta"]
    if meta["undated"]:
        title = "جمعه | " + wmeta.get("friday", "جمعهٔ هفتهٔ نسبی")
    else:
        title = "جمعه | " + branding.jdate(meta["weeks"][week]["exam"])
    day_header(t.cell(0, 0), title, "آزمون تمرینی")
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


# ---------------------------------------------------------------- یک فایل
def render_one(item: dict) -> Path:
    meta = build_meta(item)
    apply_labels(meta)
    w.annual_meta = meta
    fresh_doc()

    weeks = len(item.get("week_meta") or [])
    sheets = max(weeks * 2, 1)          # هر هفته ۲ برگ؛ مرحلهٔ ۱ = یک برگ آزمون
    total_pages = sheets

    from docx.enum.text import WD_BREAK

    for sheet in range(sheets):
        if sheet:
            p = w.doc.add_paragraph()
            tight(p)
            p.add_run().add_break(WD_BREAK.PAGE)
        week, half = sheet // 2, sheet % 2
        branding.planner_header(w, week, half)
        identity_row(meta)
        gap(1)

        if weeks:
            for day in item["days"][week * 6 + half * 3: week * 6 + half * 3 + 3]:
                render_day(meta, week, day, half)
            if half:
                render_exam_card(meta, week)
        else:
            # مرحلهٔ ۱ (نقطهٔ صفر): پنجرهٔ مطالعه ندارد — محتوا از خودِ پوستر،
            # نه یک برگِ خالی. (پیش‌تر فقط یک جملهٔ مدیریتی رندر می‌شد.)
            if item.get("panel"):
                text(w.doc.add_paragraph(), item["panel"], 9)
                gap(1)
            diag = item.get("diagnostic") or {}
            for s, t in diag.items():
                if t:
                    p = w.doc.add_paragraph()
                    text(p, f"{s}: {t}", 9)
            if diag:
                gap(1)
            for note in item.get("notes", []):
                text(w.doc.add_paragraph(), note, 9)
            gap(1)
            render_exam_card(meta, 0)

        foot = ("تست زیست: هر باکس ۲ ساعت با تحلیل؛ استراحت و آزمون در جمع "
                "ساعت نیست. | " + FA(sheet + 1) + " / " + FA(total_pages))
        text(w.doc.add_paragraph(), foot, 6)
        branding.footer(w)
        pg = w.doc.add_paragraph()
        tight(pg)
        text(pg, f"{FA(sheet + 1)} / {FA(total_pages)}", 6, align="end")

    w.doc.core_properties.title = meta["title"]
    w.doc.core_properties.subject = "برنامهٔ مطالعاتی"
    out = out_path(item)
    out.parent.mkdir(parents=True, exist_ok=True)
    save(out)
    return out, sheets


def write_readmes(built):
    """ساختارِ اورجینالِ ریپو: ۱۲ پوشهٔ ماه (حتی خالی) + README در هر سطح."""
    months = ["۰۱ - مهر", "۰۲ - آبان", "۰۳ - آذر", "۰۴ - دی", "۰۵ - بهمن",
              "۰۶ - اسفند", "۰۷ - فروردین", "۰۸ - اردیبهشت", "۰۹ - خرداد",
              "۱۰ - تیر", "۱۱ - مرداد", "۱۲ - شهریور"]
    root = ROOT / "برنامه تحصیلی"
    root.mkdir(exist_ok=True)
    by_month = {m: [] for m in months}
    undated = []
    for label, path, pages in built:
        rel = path.relative_to(root)
        if rel.parts[0] == "تاریخ اعلام‌نشده":
            undated.append((label, str(rel)))
        elif rel.parts[0] in by_month:
            by_month[rel.parts[0]].append((label, str(rel), pages))
    for m in months:
        d = root / m
        d.mkdir(exist_ok=True)
        rows = by_month.get(m, [])
        lines = [f"# {m}", ""]
        if rows:
            lines.append(f"{len(rows)} برنامهٔ آزمون در این ماه.")
            lines.append("")
            for label, rel, pages in rows:
                sub = Path(rel).parent.relative_to(m)      # مثلاً «۲۰ آذر»
                base = Path(rel).name
                stem = base.rsplit(".", 1)[0]
                lines.append(f"- {label}: [Word](<{sub}/{base}>) · "
                             f"[PDF](<{sub}/{stem}.pdf>)")
        else:
            lines.append("برنامهٔ آزمونی در این ماه نیست (طبق پوسترِ فایل جدید).")
        (d / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    # README ریشه: جدولِ همهٔ برنامه‌ها
    head = ["# برنامه‌های مطالعاتی — چتر نجات", "",
            "یک Word و یک PDF برای هر آزمون؛ تاریخ‌ها از فایل جدید (پوستر) است، "
            "نه از فایل‌های قدیمی. ۱۴ آزمون تاریخ‌دار و ۳ جامعِ بی‌تاریخ.", "",
            "| آزمون | Word | PDF |", "|---|---|---|"]
    for m in months:
        for label, rel, pages in by_month.get(m, []):
            base = Path(rel).name
            stem = base.rsplit(".", 1)[0]
            sub = str(Path(rel).parent.relative_to(m))     # «۲۰ آذر»
            head.append(f"| {label} | [Word](<{m}/{sub}/{base}>) | "
                        f"[PDF](<{m}/{sub}/{stem}.pdf>) |")
    for label, rel in undated:
        base = Path(rel).name
        stem = base.rsplit(".", 1)[0]
        parent = str(Path(rel).parent)
        head.append(f"| {label} — بدون تاریخ | [Word](<{parent}/{base}>) | "
                    f"[PDF](<{parent}/{stem}.pdf>) |")
    (root / "README.md").write_text("\n".join(head) + "\n", encoding="utf-8")


def main() -> int:
    built = []
    for item in PROGRAM["programs"]:
        out, pages = render_one(item)
        built.append((item["label"], out, pages))
        print(f"  {item['label']:<16} {pages:>2} برگ  →  "
              f"{out.relative_to(ROOT)}")
    print(f"\n{len(built)} فایل Word ساخته شد.")
    write_readmes(built)
    # فهرستِ تحویل برای چکِ بعدی
    (ROOT / "out").mkdir(exist_ok=True)
    (ROOT / "out" / "manifest.json").write_text(
        json.dumps([{"label": l, "path": str(p.relative_to(ROOT)), "pages": n}
                    for l, p, n in built], ensure_ascii=False, indent=2),
        encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
