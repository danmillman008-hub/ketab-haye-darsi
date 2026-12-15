"""ساخت فایل‌های Wordِ لایهٔ «دروس نهایی» — فقط پوشهٔ خودِ لایه.

کپی وفادارانهٔ `build_word.py` با چهار تفاوتِ لایه (هندسه، قالب، رنگ و فونت
همان `template/word_layout.py` و `template/branding.py` دست‌نخورده است):

  * ورودی: `data/program-finals.json` (خروجی build_finals.py)
  * خروجی: برنامه تحصیلی — با دروس نهایی/<ماه>/<تاریخ>/برنامه آزمون <تاریخ>
            — با دروس نهایی.docx   (+ همان PDF پس از render_pdf.mjs)
  * باکسی که subject آن «دروس نهایی» است چیدمانِ فشردهٔ fill_finals را
    می‌گیرد (درس + صفحه + ساعت در یک خانه) و آخرین خانهٔ روز می‌نشیند.
  * ردیفِ هدف: ۴۷ ساعتِ پایه + ساعت‌های دروس نهاییِ همان هفته («۴۹*»).

اجرا:  _scratch/venv/bin/python scripts/build_word_finals.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "template"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import word_layout as w                      # موتور قالب — دست‌نخورده
from word_layout import (Mm, Pt, gap, tight, grid, border, text, fill,
                         local_table, field, margins, save, metric_pair)
import branding
import build_word as bw                      # همان راه‌اندازِ سندِ تأییدشده

LAYER = json.loads((ROOT / "data" / "program-finals.json").read_text(encoding="utf-8"))
OUT_ROOT = ROOT / "برنامه تحصیلی — با دروس نهایی"
FA = branding.w_fa
TITLE = "دروس نهایی"
SUFFIX = " — با دروس نهایی"


# ---------------------------------------------------------------- پر شدن خانه
def fill_finals(content, metrics, grp):
    """چیدمان فشردهٔ باکسِ دروس نهایی: موضوع + درس‌ها/صفحه‌ها + ساعت.

    `grp` فهرستِ یک یا دو باکسِ همان خانه است (در این ساخت، همیشه یکی).
    """
    margins(content, top=.5, bottom=.3, left=1, right=1)
    hours = 0
    for i, b in enumerate(grp):
        if i == 0:
            text(content.paragraphs[0], "☐ " + b["subject"], 8.5, True)
        else:
            p = text(content.add_paragraph(), "☐ " + b["subject"], 8.5, True)
            p.paragraph_format.space_before = Pt(3)
        head, _, tail = b["topic"].partition("؛ ")
        p = text(content.add_paragraph(), head, 8.5, True)
        p.paragraph_format.space_before = Pt(1)
        p = text(content.add_paragraph(), tail, 8, False)
        p.paragraph_format.space_before = Pt(1)
        hours += b["hours"]
    metric_pair(metrics, hours, grp[0]["tests"])
    border(content, "bottom", "CCCCCC", 3)
    border(metrics, "top", "CCCCCC", 3)


# ---------------------------------------------------------------- روز و هدف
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
    has_finals = any(b.get("subject") == TITLE for b in day["boxes"])
    if has_finals:
        goal += " و دروس نهایی"
    bw.day_header(head, branding.day_label(meta, week, day), "اهداف: " + goal,
                  day["hours"], day["tests"])
    # باکسِ دروس نهایی همیشه آخرِ فهرست روز می‌نشیند تا خانه‌های اصلی اول
    # پر شوند و باکس نهایی آخرین خانهٔ خالی را بگیرد (رفتارِ همان انجین).
    boxes = sorted(day["boxes"], key=lambda x: x.get("subject") == TITLE)
    for row in [1, 3]:
        t.rows[row].height = Mm(31.8 if half == 0 else 25.8)
        t.rows[row + 1].height = Mm(5.5)
        for col in range(3):
            i = ((row - 1) // 2) * 3 + col
            b = boxes[i] if i < len(boxes) else None
            if b and b.get("subject") == TITLE:
                fill_finals(t.cell(row, col), t.cell(row + 1, col), [b])
            else:
                fill(t.cell(row, col), t.cell(row + 1, col), b)
    gap(1)


def identity_row(meta, week):
    """ردیف هویت با هدفِ هفتگیِ واقعی: ۴۷ ساعتِ پایه + دروس نهاییِ همان هفته."""
    item = meta["item"]
    days = item["days"][week * 6:(week + 1) * 6]
    extra = sum(b["hours"] for d in days for b in d["boxes"]
                if b.get("subject") == TITLE)
    t = grid(1, 5, "Planner Header", [46, 60, 34, 31, 31])
    t.rows[0].height = Mm(5.5)
    for c in t.rows[0].cells:
        c.vertical_alignment = w.WD_CELL_VERTICAL_ALIGNMENT.CENTER
        margins(c, left=1, right=1)
        for edge in ("top", "left", "right"):
            border(c, edge, val="nil")
        border(c, "bottom", "DDDDDD", 3)
    vals = ["نام داوطلب:", "رشته / پایه: تجربی / دهم تا دوازدهم", "مشاور:",
            "هدف ساعت: " + FA(47 + extra) + "*",
            "هدف تست: ۴۹۵"]
    for i, v in enumerate(vals):
        text(t.cell(0, i).paragraphs[0], v, 7.5, bold=(i >= 3))
    return t


# ---------------------------------------------------------------- مسیر خروج
def out_path(item: dict) -> Path:
    assert item["date"], f"فایلِ لایه بدون تاریخ نداریم: {item['label']}"
    y, m, d = (int(x) for x in item["date"].split("-"))
    month = branding.MONTHS[m - 1]
    school = m + 6 if m <= 6 else m - 6
    folder = OUT_ROOT / f"{FA(f'{school:02d}')} - {month}" / f"{FA(d)} {month}"
    name = f"برنامه آزمون {FA(d)} {month} {FA(y)}{SUFFIX}.docx"
    return folder / name


# ---------------------------------------------------------------- یک فایل
def render_one(item: dict):
    assert item.get("finals_layer"), item["label"]
    meta = bw.build_meta(item)
    meta["title"] += SUFFIX
    bw.apply_labels(meta)
    w.annual_meta = meta
    bw.fresh_doc()

    weeks = len(item.get("week_meta") or [])
    sheets = weeks * 2                      # هر فایلِ لایه تاریخ‌دار است
    total_pages = sheets

    from docx.enum.text import WD_BREAK

    for sheet in range(sheets):
        if sheet:
            p = w.doc.add_paragraph()
            tight(p)
            p.add_run().add_break(WD_BREAK.PAGE)
        week, half = sheet // 2, sheet % 2
        branding.planner_header(w, week, half)
        identity_row(meta, week)
        gap(1)
        for day in item["days"][week * 6 + half * 3: week * 6 + half * 3 + 3]:
            render_day(meta, week, day, half)
        if half:
            bw.render_exam_card(meta, week)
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


# ---------------------------------------------------------------- READMEها
def write_readmes(built):
    """ساختارِ ریپو: ۱۲ پوشهٔ ماه (حتی خالی) + README در هر سطح."""
    months = ["۰۱ - مهر", "۰۲ - آبان", "۰۳ - آذر", "۰۴ - دی", "۰۵ - بهمن",
              "۰۶ - اسفند", "۰۷ - فروردین", "۰۸ - اردیبهشت", "۰۹ - خرداد",
              "۱۰ - تیر", "۱۱ - مرداد", "۱۲ - شهریور"]
    root = OUT_ROOT
    root.mkdir(exist_ok=True)
    by_month = {m: [] for m in months}
    for label, path, pages in built:
        rel = path.relative_to(root)
        if rel.parts[0] in by_month:
            by_month[rel.parts[0]].append((label, str(rel), pages))
    for m in months:
        d = root / m
        d.mkdir(exist_ok=True)
        rows = by_month.get(m, [])
        lines = [f"# {m}", ""]
        if rows:
            lines.append(f"{len(rows)} برنامهٔ آزمون با دروس نهایی در این ماه.")
            lines.append("")
            for label, rel, pages in rows:
                sub = Path(rel).parent.relative_to(m)
                base = Path(rel).name
                stem = base.rsplit(".", 1)[0]
                lines.append(f"- {label}: [Word](<{sub}/{base}>) · "
                             f"[PDF](<{sub}/{stem}.pdf>)")
        else:
            lines.append("در این ماه فایلی با دروس نهایی نیست.")
        (d / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    head = ["# برنامه‌های مطالعاتی — با دروس نهایی", "",
            "لایهٔ «دروس نهایی»: همان برنامهٔ چتر نجات، با یک باکس مطالعهٔ "
            "کتابِ عمومی در خانهٔ خالیِ بعضی روزها. نیمهٔ اول کتاب‌ها از "
            "۲۱ آذر، نیمهٔ دوم تا ۲۹ اسفند، و کل کتاب یک بار دیگر از ۳۰ "
            "سفند تا ۳۰ اردیبهشت.", "",
            f"{len(built)} فایل تاریخ‌دار؛ ۲۰ آذر، جامع سوم و سه جامعِ "
            "بی‌تاریخ این لایه را ندارند (پنجره‌ای برایشان نیست یا تاریخ "
            "ندارند).", "",
            "| آزمون | Word | PDF |", "|---|---|---|"]
    for m in months:
        for label, rel, pages in by_month.get(m, []):
            base = Path(rel).name
            stem = base.rsplit(".", 1)[0]
            sub = str(Path(rel).parent.relative_to(m))
            head.append(f"| {label} | [Word](<{m}/{sub}/{base}>) | "
                        f"[PDF](<{m}/{sub}/{stem}.pdf>) |")
    (root / "README.md").write_text("\n".join(head) + "\n", encoding="utf-8")


def main() -> int:
    built = []
    for item in LAYER["programs"]:
        out, pages = render_one(item)
        built.append((item["label"], out, pages))
        print(f"  {item['label']:<16} {pages:>2} برگ  →  "
              f"{out.relative_to(ROOT)}")
    print(f"\n{len(built)} فایل Word با دروس نهایی ساخته شد.")
    write_readmes(built)
    (ROOT / "out").mkdir(exist_ok=True)
    (ROOT / "out" / "manifest-finals.json").write_text(
        json.dumps([{"label": l, "path": str(p.relative_to(ROOT)), "pages": n}
                    for l, p, n in built], ensure_ascii=False, indent=2),
        encoding="utf-8")
    print("خروجی: out/manifest-finals.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
