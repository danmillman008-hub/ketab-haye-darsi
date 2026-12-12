#!/usr/bin/env python3
"""Build print-ready Rotbeland exam booklets from the original 23-page exam PDF.

The question and solution bodies remain vector PDF content. Only the legacy school
identity/frame is removed; new Rotbeland covers, running furniture, OMR sheet,
analysis form, notes page, solution guide, key and back cover are generated.

Usage:
    python scripts/build_exam_booklet.py --input "/path/to/چاپ آزمون.pdf" --previews
"""
from __future__ import annotations

import argparse
import json
import math
import re
import tempfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import arabic_reshaper
import pymupdf as fitz
from bidi.algorithm import get_display
from PIL import Image, ImageDraw
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ContentStream
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
FONT_DIR = ROOT / "assets" / "fonts"
BRAND_DIR = ROOT / "assets" / "brand"

W, H = 595.2756, 841.8898  # ISO A4, points
GOLD = HexColor("#D1A843")
GOLD_DARK = HexColor("#9A7516")
GOLD_DEEP = HexColor("#775A00")
GOLD_LIGHT = HexColor("#FBF6E8")
GOLD_RULE = HexColor("#E9D7A8")
INK = HexColor("#17191C")
INK_2 = HexColor("#25282D")
BROWN = HexColor("#251A00")
WHITE = HexColor("#FFFFFF")
WARM = HexColor("#FAF9F5")
MUTED = HexColor("#6B7280")
LIGHT_TEXT = HexColor("#D8DADF")
RULE = HexColor("#E5E1D7")
PALE = HexColor("#F3F4F6")

BODY_X, BODY_Y, BODY_W, BODY_H = 26.0, 72.0, W - 52.0, 734.0
DOC_REF = "1405/09/21"  # Verified exam date; the source execution code is unspecified.
EXAM_DATE_ISO = "1405/09/21"
EXAM_DATE_FA = "۲۱ آذر ۱۴۰۵"
DURATION_FA = "۱۱۷"
HANDLE = "@Rotbelands"

SUBJECTS = [
    {"name": "زیست‌شناسی", "start": 1, "end": 21, "count": 21, "code": "۰۱"},
    {"name": "فیزیک", "start": 22, "end": 39, "count": 18, "code": "۰۲"},
    {"name": "شیمی", "start": 40, "end": 60, "count": 21, "code": "۰۳"},
    {"name": "ریاضی", "start": 61, "end": 80, "count": 20, "code": "۰۴"},
]

# Original PDF page (1-based) -> running-header label for question pages.
QUESTION_HEADERS = {
    1: ("زیست‌شناسی", "سؤال‌های ۱ تا ۷"),
    2: ("زیست‌شناسی", "سؤال‌های ۸ تا ۱۵"),
    3: ("زیست‌شناسی + فیزیک", "زیست ۱۶ تا ۲۱  •  فیزیک ۲۲ تا ۲۳"),
    4: ("فیزیک", "سؤال‌های ۲۴ تا ۳۱"),
    5: ("فیزیک", "سؤال‌های ۳۲ تا ۳۹"),
    6: ("شیمی", "سؤال‌های ۴۰ تا ۴۷"),
    7: ("شیمی", "سؤال‌های ۴۸ تا ۵۳"),
    8: ("شیمی", "سؤال‌های ۵۴ تا ۶۰"),
    9: ("ریاضی", "سؤال‌های ۶۱ تا ۶۹"),
    10: ("ریاضی", "سؤال‌های ۷۰ تا ۷۹"),
    11: ("ریاضی", "سؤال ۸۰ • پایان بخش سؤال‌ها"),
}

SOLUTION_HEADERS = {
    12: ("پاسخ تشریحی زیست‌شناسی", "سؤال‌های ۱ تا ۱۲"),
    13: ("زیست‌شناسی + فیزیک", "زیست ۱۳ تا ۲۱  •  فیزیک ۲۲"),
    14: ("پاسخ تشریحی فیزیک", "سؤال‌های ۲۳ تا ۲۶"),
    15: ("پاسخ تشریحی فیزیک", "سؤال‌های ۲۷ تا ۳۳"),
    16: ("پاسخ تشریحی فیزیک", "سؤال‌های ۳۴ تا ۳۸"),
    17: ("فیزیک + شیمی", "فیزیک ۳۹  •  شیمی ۴۰ تا ۴۶"),
    18: ("پاسخ تشریحی شیمی", "سؤال‌های ۴۷ تا ۵۲"),
    19: ("پاسخ تشریحی شیمی", "سؤال‌های ۵۳ تا ۶۰"),
    20: ("پاسخ تشریحی ریاضی", "سؤال‌های ۶۱ تا ۶۹"),
    21: ("پاسخ تشریحی ریاضی", "سؤال‌های ۷۰ تا ۷۵"),
    22: ("پاسخ تشریحی ریاضی", "سؤال‌های ۷۶ تا ۸۰"),
}

FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
PATH_OPS = {b"m", b"l", b"c", b"v", b"y", b"re", b"h"}
PAINT_OPS = {b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*", b"n"}
PATH_STATE_OPS = {b"w", b"J", b"j", b"M", b"d", b"ri", b"i", b"gs", b"RG", b"rg", b"G", b"g", b"K", b"k"}


def fa(value: object) -> str:
    return str(value).translate(FA_DIGITS)


def rtl(text: str) -> str:
    return get_display(arabic_reshaper.reshape(text))


def register_fonts() -> None:
    fonts = {
        "Vazir": "Vazirmatn-Regular.ttf",
        "VazirMed": "Vazirmatn-Medium.ttf",
        "VazirBold": "Vazirmatn-Bold.ttf",
        "VazirXBold": "Vazirmatn-ExtraBold.ttf",
    }
    for name, filename in fonts.items():
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / filename)))


@dataclass
class Placement:
    source_page: int  # zero-based
    clip: fitz.Rect
    dest: fitz.Rect
    scale: float


class Sheet:
    """Small top-left-coordinate drawing layer over ReportLab."""

    def __init__(self, c: canvas.Canvas, total_pages: int):
        self.c = c
        self.total_pages = total_pages

    def rect(self, x, y, w, h, fill=None, stroke=None, lw=0.8, radius=0, dash=None):
        c = self.c
        c.saveState()
        if fill is not None:
            c.setFillColor(fill)
        if stroke is not None:
            c.setStrokeColor(stroke)
            c.setLineWidth(lw)
        if dash:
            c.setDash(*dash)
        if radius:
            c.roundRect(x, H - y - h, w, h, radius, stroke=int(stroke is not None), fill=int(fill is not None))
        else:
            c.rect(x, H - y - h, w, h, stroke=int(stroke is not None), fill=int(fill is not None))
        c.restoreState()

    def line(self, x1, y1, x2, y2, color=RULE, lw=0.7, dash=None):
        c = self.c
        c.saveState()
        c.setStrokeColor(color)
        c.setLineWidth(lw)
        if dash:
            c.setDash(*dash)
        c.line(x1, H - y1, x2, H - y2)
        c.restoreState()

    def circle(self, cx, cy, r, fill=None, stroke=None, lw=0.7):
        c = self.c
        c.saveState()
        if fill is not None:
            c.setFillColor(fill)
        if stroke is not None:
            c.setStrokeColor(stroke)
            c.setLineWidth(lw)
        c.circle(cx, H - cy, r, stroke=int(stroke is not None), fill=int(fill is not None))
        c.restoreState()

    def ellipse(self, cx, cy, w, h, fill=None, stroke=None, lw=0.7):
        c = self.c
        c.saveState()
        if fill is not None:
            c.setFillColor(fill)
        if stroke is not None:
            c.setStrokeColor(stroke)
            c.setLineWidth(lw)
        c.ellipse(cx - w / 2, H - cy - h / 2, cx + w / 2, H - cy + h / 2,
                  stroke=int(stroke is not None), fill=int(fill is not None))
        c.restoreState()

    def text(self, text, x, baseline, size=10, font="Vazir", color=INK,
             align="right", persian=True, digits=True):
        if digits:
            text = fa(text)
        shaped = rtl(text) if persian else text
        c = self.c
        c.saveState()
        c.setFont(font, size)
        c.setFillColor(color)
        y = H - baseline
        if align == "right":
            c.drawRightString(x, y, shaped)
        elif align == "center":
            c.drawCentredString(x, y, shaped)
        else:
            c.drawString(x, y, shaped)
        c.restoreState()

    def width(self, text, size=10, font="Vazir", persian=True, digits=True):
        if digits:
            text = fa(text)
        shaped = rtl(text) if persian else text
        return pdfmetrics.stringWidth(shaped, font, size)

    def wrap(self, text, max_width, size=10, font="Vazir") -> list[str]:
        words = text.split()
        lines, current = [], ""
        for word in words:
            trial = word if not current else current + " " + word
            if current and self.width(trial, size, font) > max_width:
                lines.append(current)
                current = word
            else:
                current = trial
        if current:
            lines.append(current)
        return lines

    def paragraph(self, text, x, top, w, size=9.5, leading=16, font="Vazir", color=INK, max_lines=None):
        lines = self.wrap(text, w, size, font)
        if max_lines:
            lines = lines[:max_lines]
        baseline = top + size
        for line in lines:
            self.text(line, x + w, baseline, size, font, color, "right")
            baseline += leading
        return baseline

    def bullets(self, items: Sequence[str], x, first_baseline, w, size=9.0, leading=20.5):
        baseline = first_baseline
        for item in items:
            lines = self.wrap(item, w - 20, size, "Vazir")
            self.circle(x + w - 4, baseline - 3.2, 2.3, fill=GOLD_DARK)
            for line in lines:
                self.text(line, x + w - 14, baseline, size, "Vazir", INK)
                baseline += leading
        return baseline

    def image(self, path: Path, x, y, w, h):
        self.c.drawImage(ImageReader(str(path)), x, H - y - h, width=w, height=h, mask="auto")

    def dotted_field(self, label, x_right, x_left, baseline, size=9.2, label_font="VazirBold"):
        self.text(label, x_right, baseline, size, label_font, INK)
        label_w = self.width(label, size, label_font)
        end = x_right - label_w - 10
        if end > x_left:
            self.line(x_left, baseline + 3, end, baseline + 3, HexColor("#9CA3AF"), 0.65, (1, 2))

    def social_icon(self, kind, cx, cy, size=15, color=GOLD, on_dark=False):
        c = self.c
        if kind == "instagram":
            self.rect(cx - size / 2, cy - size / 2, size, size, None, color, 1.2, size * 0.28)
            self.circle(cx, cy, size * 0.23, None, color, 1.1)
            self.circle(cx + size * 0.28, cy - size * 0.28, size * 0.065, fill=color)
        else:
            self.circle(cx, cy, size / 2, fill=color)
            p = c.beginPath()
            # Recognisable paper-plane silhouette in a 24×24 top-left viewBox.
            pts = [(2.8, 10.5), (21.4, 4.0), (18.4, 20.2), (12.0, 16.5),
                   (9.8, 18.6), (9.4, 15.2), (17.4, 7.0), (7.0, 12.9)]
            p.moveTo(cx + (pts[0][0] / 24 - 0.5) * size,
                     H - (cy + (pts[0][1] / 24 - 0.5) * size))
            for px, py in pts[1:]:
                p.lineTo(cx + (px / 24 - 0.5) * size,
                         H - (cy + (py / 24 - 0.5) * size))
            p.close()
            c.saveState()
            c.setFillColor(INK)
            c.drawPath(p, stroke=0, fill=1)
            c.restoreState()

    def brand_header(self, section: str, detail: str, page_num: int, badge: str):
        # Right: brand mark and institute name.
        self.image(BRAND_DIR / "rotbeland-mark.png", 535, 17, 30, 28.2)
        self.text("موسسه مشاوره کنکور رتبه‌لند", 526, 31, 8.8, "VazirXBold", INK)
        self.text("آزمون جامع دوازدهم تجربی", 526, 46, 7.2, "Vazir", MUTED)
        # Centre: current section and question range.
        self.text(section, 364, 31, 10.8, "VazirXBold", INK)
        self.text(detail, 364, 47, 7.6, "VazirMed", GOLD_DEEP)
        # Left: document type and stable exam code.
        self.rect(28, 20, 116, 24, GOLD_LIGHT, None, radius=6)
        self.text(badge, 86, 36, 8.4, "VazirBold", GOLD_DEEP, "center")
        self.text(f"REF · {DOC_REF}", 28, 55, 6.8, "VazirBold", MUTED, "left", persian=False, digits=False)
        self.line(28, 63, 567, 63, GOLD, 1.25)
        self.footer(page_num)

    def footer(self, page_num: int):
        self.line(28, 816, 567, 816, RULE, 0.65)
        self.social_icon("telegram", 37, 827.5, 11, GOLD_DARK)
        self.social_icon("instagram", 52, 827.5, 10.5, GOLD_DARK)
        self.text(HANDLE, 60, 830.5, 7.6, "VazirBold", GOLD_DEEP, "left", persian=False, digits=False)
        self.text(f"صفحه {page_num} از {self.total_pages}", W / 2, 830.5, 7.4, "VazirMed", MUTED, "center")
        self.text(f"{EXAM_DATE_FA}  •  {DURATION_FA} دقیقه", 567, 830.5, 7.4, "Vazir", MUTED)

    def section_bar(self, y, title, note=""):
        self.rect(28, y, 539, 25, GOLD, None, radius=4)
        self.text(title, 555, y + 17, 10.0, "VazirXBold", INK)
        if note:
            self.text(note, 40, y + 16.5, 7.3, "VazirMed", BROWN, "left")

    def finish(self):
        self.c.showPage()


def draw_cover(s: Sheet, variant: str):
    c = s.c
    c.setFillColor(WHITE)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    # Hero panel.
    s.rect(26, 24, 543, 224, INK, None, radius=16)
    s.rect(26, 24, 543, 6, GOLD, None, radius=3)
    s.image(BRAND_DIR / "rotbeland-mark.png", 475, 51, 62, 58.2)
    s.text("موسسه مشاوره کنکور", 461, 72, 9.6, "VazirMed", LIGHT_TEXT)
    s.text("رتبه‌لند", 461, 99, 20, "VazirXBold", GOLD)
    s.rect(48, 51, 205, 26, INK_2, HexColor("#3A3D42"), 0.6, 7)
    s.text("گروه علوم تجربی  •  سال ۱۴۰۵–۱۴۰۶", 150.5, 68.5, 8.5, "VazirBold", GOLD, "center")
    s.text(f"REF · {DOC_REF}", 49, 101, 8.4, "VazirBold", LIGHT_TEXT, "left", persian=False, digits=False)
    s.text("دفترچه آزمون آزمایشی جامع", 537, 157, 26.5, "VazirXBold", WHITE)
    s.text("دوازدهم تجربی  |  زیست‌شناسی • فیزیک • شیمی • ریاضی", 537, 189, 10.8, "VazirMed", LIGHT_TEXT)
    s.line(49, 215, 111, 215, GOLD, 2.2)
    s.text("نسخه اختصاصی داوطلبان رتبه‌لند", 537, 222, 8.4, "Vazir", GOLD)

    # Candidate identity card.
    s.rect(36, 266, 523, 88, WHITE, RULE, 0.9, 10)
    s.rect(36, 266, 5, 88, GOLD, None, radius=2)
    s.dotted_field("نام و نام خانوادگی", 535, 298, 294)
    s.dotted_field("کد داوطلب", 268, 58, 294)
    s.dotted_field("مشاور", 535, 326, 331)
    s.dotted_field("کلاس / گروه", 290, 58, 331)

    # Four exam facts.
    gap = 8.0
    card_w = (523 - 3 * gap) / 4
    facts = [
        ("۲۱ آذر", "۱۴۰۵ • تاریخ برگزاری"),
        ("۴", "بخش اختصاصی"),
        ("۱۱۷", "دقیقه زمان آزمون"),
        ("۸۰", "سؤال چهارگزینه‌ای"),
    ]
    for i, (big, small) in enumerate(facts):
        x = 36 + i * (card_w + gap)
        s.rect(x, 370, card_w, 72, WARM, RULE, 0.7, 9)
        s.rect(x, 370, card_w, 3, GOLD, None, radius=1.5)
        s.text(big, x + card_w / 2, 404, 20 if i else 16, "VazirXBold", INK, "center")
        s.text(small, x + card_w / 2, 426, 8.0, "VazirMed", MUTED, "center")

    # Subject composition cards, ordered right-to-left.
    s.text("ترکیب دفترچه", 559, 468, 12.2, "VazirXBold", INK)
    s.line(36, 464, 445, 464, RULE, 0.7)
    for i, subj in enumerate(SUBJECTS):
        # i=0 is rightmost card.
        x = 36 + (3 - i) * (card_w + gap)
        s.rect(x, 482, card_w, 92, WHITE, GOLD_RULE, 0.9, 9)
        s.text(subj["code"], x + 12, 501, 8, "VazirBold", GOLD_DARK, "left")
        s.text(subj["name"], x + card_w - 12, 508, 12.2, "VazirXBold", INK)
        s.text(f"{subj['count']} سؤال", x + card_w / 2, 535, 10.2, "VazirBold", GOLD_DEEP, "center")
        s.text(f"سؤال {subj['start']} تا {subj['end']}", x + card_w / 2, 556, 8.0, "Vazir", MUTED, "center")

    # Compact instructions.
    s.rect(36, 592, 523, 174, GOLD_LIGHT, GOLD_RULE, 0.8, 10)
    s.text("پیش از شروع", 541, 617, 12, "VazirXBold", INK)
    s.text("EXAM BRIEF", 54, 616, 7.2, "VazirBold", GOLD_DARK, "left", persian=False, digits=False)
    final_bullet = (
        "کلید و پاسخ تشریحی در بخش دوم دفترچه است؛ تا پایان زمان آزمون به آن مراجعه نکنید."
        if variant == "full"
        else "پاسخ‌برگ را در زمان اعلام‌شده تحویل دهید و پس از تصحیح، فرم تحلیل را کامل کنید."
    )
    items = [
        "مشخصات داوطلب را روی همین صفحه و پاسخ‌برگ، پیش از شروع آزمون کامل کنید.",
        "برای هر سؤال فقط یک گزینه را علامت بزنید و شماره سؤال را با ردیف پاسخ‌برگ تطبیق دهید.",
        "زمان کل ۱۱۷ دقیقه است؛ سهم هر درس را مشخص کنید و چند دقیقه برای بازبینی بگذارید.",
        "از صفحه ۱۳ برای ثبت پاسخ و از صفحه ۱۴ برای تحلیل عملکرد پس از تصحیح استفاده کنید.",
        final_bullet,
    ]
    s.bullets(items, 54, 643, 487, 8.9, 21.5)

    s.line(36, 789, 559, 789, GOLD, 1.1)
    s.text("موسسه مشاوره کنکور رتبه‌لند", 559, 811, 8.7, "VazirBold", INK)
    s.social_icon("telegram", 43, 807, 13, GOLD_DARK)
    s.social_icon("instagram", 62, 807, 12.5, GOLD_DARK)
    s.text(HANDLE, 72, 811, 9.2, "VazirBold", GOLD_DEEP, "left", persian=False, digits=False)
    s.text("نسخه کامل" if variant == "full" else "نسخه ویژه داوطلب", W / 2, 811, 8.0, "VazirMed", MUTED, "center")
    s.finish()


def draw_omr(s: Sheet, page_num: int):
    s.brand_header("پاسخ‌برگ آزمون", "۸۰ سؤال  •  ۴ بخش اختصاصی", page_num, "پاسخ‌برگ")
    s.rect(28, 76, 539, 77, WHITE, RULE, 0.8, 8)
    s.dotted_field("نام و نام خانوادگی", 552, 306, 101, 9.0)
    s.dotted_field("مشاور", 280, 48, 101, 9.0)
    s.text("کد داوطلب", 552, 132, 8.8, "VazirBold", INK)
    for i in range(8):
        x = 362 + i * 19
        s.rect(x, 117, 16, 20, WARM, HexColor("#9CA3AF"), 0.7, 2)
    s.dotted_field("امضای داوطلب", 326, 48, 132, 8.8)

    s.rect(28, 163, 539, 29, GOLD_LIGHT, GOLD_RULE, 0.6, 6)
    s.text("هر بیضی را کامل و تمیز پر کنید؛ برای هر سؤال تنها یک گزینه مجاز است.", W / 2, 182, 8.8, "VazirBold", BROWN, "center")

    gap = 10.0
    col_w = (539 - 3 * gap) / 4
    card_y, card_h = 204, 578
    for i, subj in enumerate(SUBJECTS):
        x = 28 + (3 - i) * (col_w + gap)
        s.rect(x, card_y, col_w, card_h, WHITE, GOLD_RULE, 0.85, 7)
        s.rect(x, card_y, col_w, 38, GOLD, None, radius=7)
        # Square off the lower header corners for a crisp Swiss form bar.
        s.rect(x, card_y + 27, col_w, 11, GOLD, None)
        s.text(subj["name"], x + col_w / 2, card_y + 17, 10.4, "VazirXBold", INK, "center")
        s.text(f"سؤال {subj['start']} تا {subj['end']}", x + col_w / 2, card_y + 31, 7.0, "VazirMed", BROWN, "center")
        row_h = 21.0
        start_y = card_y + 43
        for row, q in enumerate(range(subj["start"], subj["end"] + 1)):
            ry = start_y + row * row_h
            if row % 2 == 1:
                s.rect(x + 3, ry, col_w - 6, row_h, WARM, None)
            s.text(q, x + col_w - 12, ry + 14, 8.3, "VazirBold", INK, "center")
            for j in range(4):
                cx = x + col_w - 37 - j * 21.5
                cy = ry + 10.5
                s.ellipse(cx, cy, 15.5, 11.0, WHITE, HexColor("#737983"), 0.65)
                s.text(j + 1, cx, ry + 13.4, 6.7, "VazirMed", HexColor("#9CA3AF"), "center")
            s.line(x + 6, ry + row_h, x + col_w - 6, ry + row_h, HexColor("#EFEFF1"), 0.35)
        s.text("زمان پاسخ‌گویی: ......... دقیقه", x + col_w / 2, 713, 7.8, "VazirMed", MUTED, "center")
        s.rect(x + 5, 726, col_w - 10, 48, WARM, None, radius=5)
        s.text("صحیح: .....   غلط: .....", x + col_w / 2, 744, 7.7, "VazirMed", INK, "center")
        s.text("سفید: .....   درصد: .....٪", x + col_w / 2, 763, 7.7, "VazirBold", GOLD_DEEP, "center")
    s.finish()


def draw_table_grid(s: Sheet, x, y, widths: Sequence[float], header_h: float, row_h: float,
                    headers: Sequence[str], rows: Sequence[Sequence[str]], total_row=False):
    """Draw an RTL table. widths and headers are given right-to-left."""
    total_w = sum(widths)
    s.rect(x, y, total_w, header_h + row_h * len(rows), WHITE, GOLD_RULE, 0.8, 4)
    s.rect(x, y, total_w, header_h, PALE, None)
    # Vertical boundaries, walking from right to left.
    right = x + total_w
    cursor = right
    centers = []
    for idx, (w, label) in enumerate(zip(widths, headers)):
        left = cursor - w
        centers.append((left + cursor) / 2)
        s.text(label, (left + cursor) / 2, y + 17.5, 8.0, "VazirBold", INK, "center")
        if idx:
            s.line(cursor, y, cursor, y + header_h + row_h * len(rows), RULE, 0.55)
        cursor = left
    for r_idx, row in enumerate(rows):
        ry = y + header_h + r_idx * row_h
        is_total = total_row and r_idx == len(rows) - 1
        if is_total:
            s.rect(x + 1, ry, total_w - 2, row_h, GOLD_LIGHT, None)
        elif r_idx % 2:
            s.rect(x + 1, ry, total_w - 2, row_h, WARM, None)
        s.line(x, ry, x + total_w, ry, RULE, 0.55)
        for c_idx, value in enumerate(row):
            font = "VazirXBold" if c_idx == 0 or is_total else "Vazir"
            color = GOLD_DEEP if is_total and c_idx > 0 else INK
            s.text(value, centers[c_idx], ry + row_h / 2 + 3.3, 8.6, font, color, "center")
    return y + header_h + row_h * len(rows)


def draw_analysis(s: Sheet, page_num: int):
    s.brand_header("تحلیل و پایش عملکرد", "فرم اختصاصی پس از تصحیح آزمون", page_num, "فرم تحلیل")
    s.rect(28, 76, 539, 50, WHITE, RULE, 0.8, 7)
    s.dotted_field("نام داوطلب", 552, 392, 102, 8.8)
    s.dotted_field("کد داوطلب", 374, 260, 102, 8.8)
    s.dotted_field("مشاور", 242, 48, 102, 8.8)

    s.section_bar(140, "۱. جمع‌بندی عملکرد دروس", "زمان را به دقیقه و درصد را بر اساس دستور مجری ثبت کنید")
    draw_table_grid(
        s, 28, 165,
        [86, 66, 60, 60, 60, 72, 135], 26, 28,
        ["درس", "زمان", "صحیح", "غلط", "سفید", "درصد", "هدف آزمون بعد"],
        [
            ["زیست‌شناسی", ".....", ".....", ".....", ".....", ".....٪", "................"],
            ["فیزیک", ".....", ".....", ".....", ".....", ".....٪", "................"],
            ["شیمی", ".....", ".....", ".....", ".....", ".....٪", "................"],
            ["ریاضی", ".....", ".....", ".....", ".....", ".....٪", "................"],
            ["جمع کل / میانگین", "۱۱۷", ".....", ".....", ".....", ".....٪", "................"],
        ],
        total_row=True,
    )

    s.section_bar(347, "۲. کاوش ۶ خطای مهم یا آموزنده", "سؤال‌های غلط، سفید یا شکی را اولویت‌بندی کنید")
    x, y, total_w, header_h, row_h = 28, 372, 539, 26, 27
    widths = [48, 116, 190, 185]
    headers = ["سؤال", "درس / مبحث", "علت خطا", "اقدام اصلاحی"]
    s.rect(x, y, total_w, header_h + 6 * row_h, WHITE, GOLD_RULE, 0.8, 4)
    s.rect(x, y, total_w, header_h, PALE, None)
    cursor = x + total_w
    centers = []
    for idx, (w, label) in enumerate(zip(widths, headers)):
        left = cursor - w
        centers.append((left, cursor))
        s.text(label, (left + cursor) / 2, y + 17.5, 8.0, "VazirBold", INK, "center")
        if idx:
            s.line(cursor, y, cursor, y + header_h + 6 * row_h, RULE, 0.55)
        cursor = left
    causes = [("مفهومی", "محاسباتی"), ("بی‌دقتی", "زمان")]
    for r in range(6):
        ry = y + header_h + r * row_h
        if r % 2:
            s.rect(x + 1, ry, total_w - 2, row_h, WARM, None)
        s.line(x, ry, x + total_w, ry, RULE, 0.5)
        s.text(".....", sum(centers[0]) / 2, ry + 17.5, 8.4, "Vazir", MUTED, "center")
        s.line(centers[1][0] + 8, ry + 18, centers[1][1] - 8, ry + 18, HexColor("#BFC3C8"), 0.55, (1, 2))
        s.line(centers[3][0] + 8, ry + 18, centers[3][1] - 8, ry + 18, HexColor("#BFC3C8"), 0.55, (1, 2))
        c_left, c_right = centers[2]
        cell_w = c_right - c_left
        for line_idx, pair in enumerate(causes):
            for col_idx, label in enumerate(pair):
                # Two RTL checkbox labels per line.
                right_edge = c_right - 10 - col_idx * (cell_w / 2)
                baseline = ry + 10.5 + line_idx * 10.2
                s.rect(right_edge - 6, baseline - 6.1, 6, 6, WHITE, MUTED, 0.5, 0.6)
                s.text(label, right_edge - 9.5, baseline, 7.1, "Vazir", INK)

    s.section_bar(574, "۳. برنامه اقدام تا آزمون بعد", "اقدام‌ها را کوتاه، قابل اندازه‌گیری و زمان‌دار بنویسید")
    s.rect(28, 599, 539, 107, WHITE, GOLD_RULE, 0.8, 5)
    prompts = [
        "مبحث یا مهارتی که باید مرور شود:",
        "تمرین هدفمند (تعداد تست و بازه زمانی):",
        "اصلاح روش آزمون‌دادن یا مدیریت زمان:",
    ]
    for idx, prompt in enumerate(prompts):
        ry = 599 + idx * 35.5
        if idx:
            s.line(28, ry, 567, ry, RULE, 0.5)
        s.circle(550, ry + 17.5, 9, fill=GOLD_LIGHT, stroke=GOLD_RULE, lw=0.6)
        s.text(idx + 1, 550, ry + 21, 8.3, "VazirXBold", GOLD_DEEP, "center")
        s.text(prompt, 535, ry + 21, 8.8, "VazirBold", INK)
        pw = s.width(prompt, 8.8, "VazirBold")
        s.line(45, ry + 23, 535 - pw - 15, ry + 23, HexColor("#AEB3BA"), 0.6, (1, 2))

    s.section_bar(720, "۴. جمع‌بندی شخصی")
    card_w = 264
    for idx, title in enumerate(["مهم‌ترین تغییر برای آزمون بعد", "نکته مثبت این آزمون"]):
        cx = 28 + idx * (card_w + 11)
        s.rect(cx, 745, card_w, 50, WARM, RULE, 0.7, 6)
        s.text(title, cx + card_w - 12, 765, 8.5, "VazirBold", INK)
        s.line(cx + 12, 784, cx + card_w - 12, 784, HexColor("#AEB3BA"), 0.55, (1, 2))
    s.finish()


def draw_solution_divider(s: Sheet, page_num: int):
    s.image(BRAND_DIR / "rotbeland-mark.png", 517, 30, 44, 41.3)
    s.text("موسسه مشاوره کنکور رتبه‌لند", 506, 48, 10.0, "VazirXBold", INK)
    s.text(f"REF · {DOC_REF}", 34, 48, 8.2, "VazirBold", MUTED, "left", persian=False, digits=False)
    s.line(34, 88, 561, 88, GOLD, 1.4)

    s.image(BRAND_DIR / "rotbeland-mark.png", 54, 128, 116, 109)
    s.text("پاسخنامه تشریحی", 548, 172, 32, "VazirXBold", INK)
    s.text("تحلیل گزینه‌ها و راه‌حل کامل ۸۰ سؤال", 548, 207, 12.2, "VazirMed", GOLD_DEEP)
    s.text("بخش دوم دفترچه آزمون جامع دوازدهم تجربی", 548, 234, 9.0, "Vazir", MUTED)

    s.text("راهنمای صفحات", 559, 281, 12, "VazirXBold", INK)
    draw_table_grid(
        s, 36, 296, [194, 190, 155], 30, 41,
        ["بخش", "شماره سؤال‌ها", "صفحه دفترچه"],
        [
            ["زیست‌شناسی", "۱ تا ۲۱", "۱۶ تا ۱۷"],
            ["فیزیک", "۲۲ تا ۳۹", "۱۷ تا ۲۱"],
            ["شیمی", "۴۰ تا ۶۰", "۲۱ تا ۲۳"],
            ["ریاضی", "۶۱ تا ۸۰", "۲۴ تا ۲۶"],
            ["پاسخنامه کلیدی", "۱ تا ۸۰", "۲۷"],
        ],
    )

    steps = [
        ("۰۳", "ثبت و اقدام", "علت خطا و اقدام اصلاحی را در فرم تحلیل صفحه ۱۴ بنویسید."),
        ("۰۲", "مطالعه فعال", "راه‌حل سؤال‌های غلط و شکی را بدون نگاه‌کردن مجدد بازسازی کنید."),
        ("۰۱", "تصحیح آگاهانه", "ابتدا پاسخ‌برگ را با کلید بسنجید و سؤال‌های شکی را مشخص کنید."),
    ]
    gap = 12
    sw = (523 - 2 * gap) / 3
    for i, (num, title, body) in enumerate(steps):
        x = 36 + i * (sw + gap)
        s.rect(x, 552, sw, 132, WARM, RULE, 0.75, 9)
        s.text(num, x + 14, 576, 9, "VazirBold", GOLD_DARK, "left")
        s.text(title, x + sw - 14, 580, 11.2, "VazirXBold", INK)
        s.paragraph(body, x + 14, 596, sw - 28, 8.7, 16, "Vazir", MUTED)

    s.rect(36, 712, 523, 58, GOLD_LIGHT, GOLD_RULE, 0.8, 9)
    s.text("«موفقیت، استمرار روزانه در کارهای کوچک است.»", W / 2, 747, 12.0, "VazirBold", GOLD_DEEP, "center")
    s.footer(page_num)
    s.finish()


def draw_key_card(s: Sheet, x, y, w, h, subject: dict, answers: dict[int, int]):
    s.rect(x, y, w, h, WHITE, GOLD_RULE, 0.85, 8)
    s.rect(x, y, w, 36, GOLD, None, radius=8)
    s.rect(x, y + 25, w, 11, GOLD, None)
    s.text(subject["name"], x + w - 14, y + 23, 11.0, "VazirXBold", INK)
    s.text(f"{subject['start']} تا {subject['end']}", x + 14, y + 22, 8.0, "VazirBold", BROWN, "left")
    questions = list(range(subject["start"], subject["end"] + 1))
    cols = 3
    per_col = 7
    inner_pad = 8
    cell_w = (w - 2 * inner_pad) / cols
    row_h = 29.5
    start_y = y + 43
    for idx, q in enumerate(questions):
        col = idx // per_col  # 0 = rightmost
        row = idx % per_col
        cell_right = x + w - inner_pad - col * cell_w
        cell_left = cell_right - cell_w
        ry = start_y + row * row_h
        if row % 2:
            s.rect(cell_left + 1, ry, cell_w - 2, row_h - 2, WARM, None, radius=3)
        s.text(q, cell_right - 8, ry + 19, 9.0, "VazirBold", INK)
        s.text("–", cell_right - 31, ry + 18.5, 8, "Vazir", MUTED, "center")
        s.rect(cell_left + 8, ry + 5, 22, 20, GOLD_LIGHT, GOLD_RULE, 0.65, 5)
        s.text(answers[q], cell_left + 19, ry + 19.5, 10.2, "VazirXBold", GOLD_DEEP, "center")


def draw_answer_key(s: Sheet, page_num: int, answers: dict[int, int]):
    s.brand_header("پاسخنامه کلیدی", "بازبینی سریع پاسخ ۸۰ سؤال", page_num, "کلید")
    s.rect(28, 76, 539, 32, GOLD_LIGHT, GOLD_RULE, 0.65, 6)
    s.text("این صفحه پس از پایان زمان آزمون و برای تصحیح پاسخ‌برگ استفاده شود.", W / 2, 97, 9.0, "VazirBold", BROWN, "center")
    gap = 14
    cw = (539 - gap) / 2
    draw_key_card(s, 28 + cw + gap, 124, cw, 264, SUBJECTS[0], answers)
    draw_key_card(s, 28, 124, cw, 264, SUBJECTS[1], answers)
    draw_key_card(s, 28 + cw + gap, 404, cw, 264, SUBJECTS[2], answers)
    draw_key_card(s, 28, 404, cw, 264, SUBJECTS[3], answers)

    s.rect(28, 686, 539, 108, WARM, RULE, 0.8, 8)
    s.text("ثبت درصد و هدف آزمون بعد", 552, 710, 10.8, "VazirXBold", INK)
    labels = ["میانگین کل: ........٪", "ریاضی: ........٪", "شیمی: ........٪", "فیزیک: ........٪", "زیست: ........٪"]
    xs = [75, 184, 291, 399, 510]
    for x, label in zip(xs, labels):
        s.text(label, x, 741, 8.7, "VazirBold", GOLD_DEEP, "center")
    s.line(44, 756, 551, 756, RULE, 0.6)
    s.text("درصد بدون نمره منفی = (صحیح ÷ کل سؤال‌های درس) × ۱۰۰؛ در صورت اعمال نمره منفی، دستور مجری معیار است.",
           W / 2, 777, 7.5, "Vazir", MUTED, "center")
    s.finish()


def draw_dot_grid(s: Sheet, x, y, w, h, step=18):
    c = s.c
    c.saveState()
    c.setFillColor(HexColor("#D6D2C8"))
    rows = int(h // step)
    cols = int(w // step)
    for r in range(rows + 1):
        for col in range(cols + 1):
            c.circle(x + col * step, H - (y + r * step), 0.65, stroke=0, fill=1)
    c.restoreState()


def draw_notes_page(s: Sheet, page_num: int):
    s.brand_header("برگه محاسبات و یادداشت", "فضای آزاد برای حل سؤال‌ها و ثبت نکته‌ها", page_num, "یادداشت")
    s.rect(28, 78, 539, 82, WARM, RULE, 0.75, 8)
    s.text("زمان‌بندی من در جلسه آزمون", 552, 101, 10.2, "VazirXBold", INK)
    gap = 8
    cw = (515 - 3 * gap) / 4
    for i, subj in enumerate(SUBJECTS):
        x = 40 + (3 - i) * (cw + gap)
        s.rect(x, 113, cw, 34, WHITE, GOLD_RULE, 0.6, 5)
        s.text(subj["name"], x + cw - 8, 128, 7.8, "VazirBold", INK)
        s.text("از ........ تا ........", x + cw / 2, 141, 7.0, "Vazir", MUTED, "center")
    s.rect(28, 176, 539, 616, WHITE, RULE, 0.65, 6)
    draw_dot_grid(s, 46, 194, 503, 580, 18)
    s.finish()


def draw_back_cover(s: Sheet, variant: str, total_pages: int):
    c = s.c
    c.setFillColor(WARM)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    s.rect(26, 24, 543, 794, None, GOLD, 1.1, 18)
    s.rect(26, 24, 543, 7, GOLD, None, radius=3)
    logo_w = 188
    logo_h = logo_w * 657 / 562
    s.image(BRAND_DIR / "rotbeland-logo.png", (W - logo_w) / 2, 126, logo_w, logo_h)
    s.text("موسسه مشاوره کنکور رتبه‌لند", W / 2, 403, 18.5, "VazirXBold", INK, "center")
    s.text("تمرین هدفمند، تحلیل دقیق، پیشرفت پیوسته", W / 2, 435, 11.2, "VazirMed", GOLD_DEEP, "center")
    s.line(W / 2 - 45, 459, W / 2 + 45, 459, GOLD, 1.8)
    s.rect(110, 491, W - 220, 78, WHITE, RULE, 0.75, 10)
    s.text("«موفقیت، استمرار روزانه", W / 2, 523, 12.2, "VazirBold", INK, "center")
    s.text("در کارهای کوچک است.»", W / 2, 547, 12.2, "VazirBold", INK, "center")

    s.rect(74, 618, W - 148, 132, INK, None, radius=14)
    s.text("همراه شما در مسیر رتبه‌سازی", W / 2, 649, 11.2, "VazirBold", WHITE, "center")
    s.social_icon("telegram", 364, 688, 18, GOLD, True)
    s.text("تلگرام", 348, 692, 9.2, "VazirMed", LIGHT_TEXT)
    s.social_icon("instagram", 226, 688, 17, GOLD, True)
    s.text("اینستاگرام", 209, 692, 9.2, "VazirMed", LIGHT_TEXT)
    s.text(HANDLE, W / 2, 721, 13, "VazirBold", GOLD, "center", persian=False, digits=False)
    label = "نسخه کامل" if variant == "full" else "نسخه ویژه داوطلب"
    s.text(f"{label}  •  {total_pages} صفحه  •  {EXAM_DATE_FA}", W / 2, 786, 8.2, "Vazir", MUTED, "center")
    s.finish()


def draw_sparse_notes(s: Sheet, top: float, title: str, subtitle: str):
    top = max(215, top + 20)
    if top > 690:
        return
    s.rect(42, top, W - 84, 790 - top, WARM, RULE, 0.7, 9)
    s.text(title, W - 58, top + 25, 10.2, "VazirXBold", INK)
    s.text(subtitle, 58, top + 24, 7.7, "Vazir", MUTED, "left")
    draw_dot_grid(s, 62, top + 44, W - 124, 790 - top - 58, 18)


def _path_bbox(path) -> tuple[float, float, float, float] | None:
    xs, ys = [], []
    for op, values in path:
        nums = [float(v) for v in values]
        if op == b"re":
            x, y, w, h = nums
            xs.extend([x, x + w])
            ys.extend([y, y + h])
        else:
            xs.extend(nums[0::2])
            ys.extend(nums[1::2])
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def _is_legacy_frame(path, operator: bytes, page_index: int) -> bool:
    """Identify only the Word template's rounded frame and horizontal separators."""
    if operator != b"S" or not path:
        return False
    bbox = _path_bbox(path)
    if not bbox:
        return False
    x0, y0, x1, y1 = bbox
    border = (len(path) >= 8 and abs(x0 - 28.4) < 1 and abs(y0 - 40.1) < 1
              and abs(x1 - 567.0) < 1 and abs(y1 - 813.5) < 1)
    footer = (len(path) == 2 and abs(x0 - 28.3) < 1 and abs(x1 - 566.9) < 1
              and abs(y0 - 790.9) < 0.5 and abs(y1 - 790.9) < 0.5)
    first_header = (page_index == 0 and len(path) == 2 and abs(y0 - 136.5) < 0.5
                    and abs(y1 - 136.5) < 0.5 and x1 - x0 > 500)
    return border or footer or first_header


def strip_legacy_vector_frame(source: Path, destination: Path) -> None:
    """Remove legacy frame paths without touching overlapping answers or diagrams."""
    reader = PdfReader(str(source))
    writer = PdfWriter()
    for page_index, page in enumerate(reader.pages):
        stream = ContentStream(page.get_contents(), reader)
        output, path, path_indices = [], [], []
        for operands, operator in stream.operations:
            if operator in PATH_OPS:
                path.append((operator, operands))
                path_indices.append(len(output))
                output.append((operands, operator))
                continue
            if operator in PAINT_OPS:
                if _is_legacy_frame(path, operator, page_index):
                    for index in path_indices:
                        output[index] = None
                else:
                    output.append((operands, operator))
                path, path_indices = [], []
                continue
            if path and operator not in PATH_STATE_OPS:
                path, path_indices = [], []
            output.append((operands, operator))
        stream.operations = [item for item in output if item is not None]
        writer.add_page(page)
        writer.pages[-1].replace_contents(stream)
    with destination.open("wb") as handle:
        writer.write(handle)


def sanitize_source(filtered: Path, destination: Path) -> None:
    """Remove gifted-school text/logo, watermark and old folios; retain all exam content."""
    doc = fitz.open(filtered)
    if len(doc) != 23:
        raise ValueError(f"Expected a 23-page source PDF, received {len(doc)} pages.")
    for page_index in range(22):
        page = doc[page_index]
        # Text-only redaction pass; vector equations/diagrams cannot be affected.
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                text = "".join(span["text"] for span in line["spans"]).strip()
                if not text:
                    continue
                rect = fitz.Rect(line["bbox"])
                remove = False
                if page_index == 0 and rect.y1 < 137:
                    remove = True
                if "دبیرستان استعدادهای درخشان" in text or text == "عالمه مجلسی":
                    remove = True
                if "آزمون آزمایشی رتبه لند" in text and line["dir"] != (1.0, 0.0):
                    remove = True
                if page_index == 11 and "پاسخنامه تشریحی" in text:
                    remove = True
                if rect.y0 > 794 and 280 < rect.x0 < 310 and text == str(page_index + 1):
                    remove = True
                if remove:
                    page.add_redact_annot(rect + (-0.8, -0.8, 0.8, 0.8), fill=None, cross_out=False)
        page.apply_redactions(
            images=fitz.PDF_REDACT_IMAGE_NONE,
            graphics=fitz.PDF_REDACT_LINE_ART_NONE,
            text=fitz.PDF_REDACT_TEXT_REMOVE,
        )
        # The source's only raster image on these pages is the school emblem.
        for image in list(page.get_images(full=True)):
            for rect in page.get_image_rects(image[0]):
                if (page_index == 0 and rect.y1 < 137) or (275 < rect.x0 < 277 and rect.y0 < 25):
                    page.add_redact_annot(rect + (-1, -1, 1, 1), fill=None, cross_out=False)
        page.apply_redactions(
            images=fitz.PDF_REDACT_IMAGE_REMOVE,
            graphics=fitz.PDF_REDACT_LINE_ART_NONE,
            text=fitz.PDF_REDACT_TEXT_NONE,
        )
        if page.get_images(full=True):
            raise ValueError(f"Unexpected raster image remains on sanitized source page {page_index + 1}")
        remaining = page.get_text()
        for phrase in ("دبیرستان استعدادهای", "عالمه مجلسی", "علامه مجلسی", "کد اجرا: نامشخص"):
            if phrase in remaining:
                raise ValueError(f"Legacy school/header text remains on source page {page_index + 1}: {phrase}")
    doc.save(destination, garbage=4, deflate=True)
    doc.close()


def visible_ink_clip(page: fitz.Page, page_index: int) -> fitz.Rect:
    """Find the true visible body bounds at 144 dpi; output itself stays vector."""
    region = fitz.Rect(31.0, 138.0 if page_index == 0 else 61.7, 564.0, 824.0)
    scale = 2.0
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=region,
                          colorspace=fitz.csGRAY, alpha=False)
    image = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    # Ignore the original #F9F9F9 canvas; capture every printed glyph/line.
    mask = image.point(lambda value: 255 if value < 242 else 0)
    bbox = mask.getbbox()
    if not bbox:
        raise ValueError(f"No visible exam content found on source page {page_index + 1}.")
    x0, y0, x1, y1 = bbox
    clip = fitz.Rect(
        region.x0 + x0 / scale - 3.0,
        region.y0 + y0 / scale - 3.0,
        region.x0 + x1 / scale + 3.0,
        region.y0 + y1 / scale + 3.0,
    )
    return clip & region


def calculate_placements(doc: fitz.Document) -> dict[int, Placement]:
    placements = {}
    for page_index in range(22):
        clip = visible_ink_clip(doc[page_index], page_index)
        scale = min(BODY_W / clip.width, BODY_H / clip.height, 1.035)
        # Keep dense pages top-aligned; never upscale beyond the house type scale.
        width, height = clip.width * scale, clip.height * scale
        x0 = BODY_X + (BODY_W - width) / 2
        y0 = BODY_Y
        dest = fitz.Rect(x0, y0, x0 + width, y0 + height)
        placements[page_index] = Placement(page_index, clip, dest, scale)
    return placements


def validate_question_map(doc: fitz.Document) -> dict[int, int]:
    """Confirm the original 10.5 pt question stems cover Q1–Q80 exactly once."""
    expected = {
        0: (1, 7), 1: (8, 15), 2: (16, 23), 3: (24, 31), 4: (32, 39),
        5: (40, 47), 6: (48, 53), 7: (54, 60), 8: (61, 69),
        9: (70, 79), 10: (80, 80),
    }
    found: dict[int, int] = {}
    for page_index, (first, last) in expected.items():
        page_questions = []
        for block in doc[page_index].get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                text = "".join(span["text"] for span in line["spans"])
                match = re.search(r"-\s*(\d+)\s*$", text)
                if not match:
                    continue
                if any(span["font"] == "BKoodak-Bold" and abs(span["size"] - 10.5) < 0.05
                       for span in line["spans"]):
                    page_questions.append(int(match.group(1)))
        if sorted(page_questions) != list(range(first, last + 1)):
            raise ValueError(f"Unexpected question map on source page {page_index + 1}: {page_questions}")
        found.update({question: page_index + 1 for question in page_questions})
    if set(found) != set(range(1, 81)):
        raise ValueError("The source does not contain exactly Q1–Q80.")
    return found


def extract_and_validate_answers(source: Path) -> dict[int, int]:
    doc = fitz.open(source)
    validate_question_map(doc)
    spans = [span for block in doc[22].get_text("dict")["blocks"]
             for line in block.get("lines", []) for span in line["spans"]]
    key: dict[int, int] = {}
    for span in spans:
        text = span["text"].strip()
        if not text.isdigit() or span["font"] != "BKoodak-Bold":
            continue
        question = int(text)
        x0, y0, x1, _ = span["bbox"]
        if not (1 <= question <= 80 and 130 < y0 < 340):
            continue
        candidates = [
            candidate for candidate in spans
            if candidate["text"].strip() in {"1", "2", "3", "4"}
            and candidate["font"] == "BKoodak-Bold"
            and abs(candidate["bbox"][1] - y0) < 1.0
            and 10 < candidate["bbox"][0] - x1 < 20
        ]
        if len(candidates) == 1:
            key[question] = int(candidates[0]["text"].strip())

    detailed: dict[int, int] = {}
    for page_index in range(11, 22):
        for block in doc[page_index].get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                text = "".join(span["text"] for span in line["spans"])
                match = re.search(r"([1-4])\s*گزینه.*-\s*(\d+)\s*$", text)
                if match:
                    detailed[int(match.group(2))] = int(match.group(1))
    doc.close()
    if set(key) != set(range(1, 81)):
        raise ValueError(f"Could not extract all 80 key entries; missing {sorted(set(range(1, 81)) - set(key))}")
    if set(detailed) != set(range(1, 81)):
        raise ValueError("Could not validate all 80 detailed-solution headings.")
    mismatches = [q for q in range(1, 81) if key[q] != detailed[q]]
    if mismatches:
        raise ValueError(f"Answer key disagrees with detailed solutions for questions: {mismatches}")
    return key


def make_template(path: Path, variant: str, answers: dict[int, int], placements: dict[int, Placement]) -> list[tuple[int, int]]:
    """Create all static pages and return (output_page_index, source_page_index) mappings."""
    total = 28 if variant == "full" else 16
    c = canvas.Canvas(str(path), pagesize=(W, H), pageCompression=1)
    c.setTitle("دفترچه آزمون آزمایشی جامع رتبه‌لند")
    c.setAuthor("موسسه مشاوره کنکور رتبه‌لند")
    c.setSubject(f"دوازدهم تجربی | تاریخ آزمون {EXAM_DATE_ISO}")
    c.setCreator("Rotbeland Exam Booklet Builder")
    s = Sheet(c, total)
    mappings: list[tuple[int, int]] = []

    draw_cover(s, variant)  # output page 1
    for source_page in range(1, 12):  # original pages 1..11 -> output 2..12
        page_num = source_page + 1
        section, detail = QUESTION_HEADERS[source_page]
        s.brand_header(section, detail, page_num, "دفترچه سؤال‌ها")
        if source_page == 11:
            placement = placements[10]
            draw_sparse_notes(s, placement.dest.y1, "فضای محاسبات و یادداشت",
                              "پایان سؤال‌ها • شماره پاسخ‌ها را با پاسخ‌برگ تطبیق دهید")
        s.finish()
        mappings.append((page_num - 1, source_page - 1))

    draw_omr(s, 13)
    draw_analysis(s, 14)
    if variant == "full":
        draw_solution_divider(s, 15)
        for source_page in range(12, 23):  # original pages 12..22 -> output 16..26
            page_num = source_page + 4
            section, detail = SOLUTION_HEADERS[source_page]
            s.brand_header(section, detail, page_num, "پاسخ تشریحی")
            if source_page == 22:
                placement = placements[21]
                draw_sparse_notes(s, placement.dest.y1 + 15, "نکته‌های من از پاسخ تشریحی",
                                  "کلید نهایی در صفحه ۲۷")
            s.finish()
            mappings.append((page_num - 1, source_page - 1))
        draw_answer_key(s, 27, answers)
    else:
        draw_notes_page(s, 15)
    draw_back_cover(s, variant, total)
    c.save()
    return mappings


def table_of_contents(variant: str) -> list[list]:
    toc = [
        [1, "جلد و راهنمای آزمون", 1],
        [1, "دفترچه سؤال‌ها", 2],
        [2, "زیست‌شناسی — سؤال ۱ تا ۲۱", 2],
        [2, "فیزیک — سؤال ۲۲ تا ۳۹", 4],
        [2, "شیمی — سؤال ۴۰ تا ۶۰", 7],
        [2, "ریاضی — سؤال ۶۱ تا ۸۰", 10],
        [1, "پاسخ‌برگ ۸۰ سؤال", 13],
        [1, "فرم تحلیل و پایش عملکرد", 14],
    ]
    if variant == "full":
        toc += [
            [1, "پاسخنامه تشریحی", 15],
            [2, "پاسخ تشریحی زیست‌شناسی", 16],
            [2, "پاسخ تشریحی فیزیک", 17],
            [2, "پاسخ تشریحی شیمی", 21],
            [2, "پاسخ تشریحی ریاضی", 24],
            [1, "پاسخنامه کلیدی", 27],
        ]
    else:
        toc.append([1, "برگه محاسبات و یادداشت", 15])
    toc.append([1, "صفحه پایانی و راه‌های ارتباطی", 28 if variant == "full" else 16])
    return toc


def assemble_booklet(template: Path, sanitized: Path, output: Path,
                     mappings: list[tuple[int, int]], placements: dict[int, Placement], variant: str) -> None:
    doc = fitz.open(template)
    source = fitz.open(sanitized)
    for output_index, source_index in mappings:
        placement = placements[source_index]
        doc[output_index].show_pdf_page(
            placement.dest, source, source_index,
            clip=placement.clip, keep_proportion=True, overlay=True,
        )
    doc.set_toc(table_of_contents(variant))
    # The same verified handle is used for Telegram and Instagram in the brand forms.
    last_index = len(doc) - 1
    for index, page in enumerate(doc):
        if index == 0:
            icon_boxes = [(fitz.Rect(34, 798, 51, 816), "https://t.me/Rotbelands"),
                          (fitz.Rect(53, 798, 71, 816), "https://www.instagram.com/Rotbelands/")]
        elif index == last_index:
            icon_boxes = [(fitz.Rect(351, 676, 377, 701), "https://t.me/Rotbelands"),
                          (fitz.Rect(213, 676, 239, 701), "https://www.instagram.com/Rotbelands/"),
                          (fitz.Rect(W / 2 - 65, 707, W / 2 + 65, 727), "https://t.me/Rotbelands")]
        else:
            icon_boxes = [(fitz.Rect(29, 820, 44, 835), "https://t.me/Rotbelands"),
                          (fitz.Rect(45, 820, 60, 835), "https://www.instagram.com/Rotbelands/")]
            icon_boxes.extend((rect, "https://t.me/Rotbelands") for rect in page.search_for("@Rotbelands"))
        for rect, uri in icon_boxes:
            page.insert_link({"kind": fitz.LINK_URI, "from": rect, "uri": uri})
    metadata = doc.metadata
    metadata.update({
        "title": "دفترچه آزمون آزمایشی جامع رتبه‌لند — دوازدهم تجربی",
        "author": "موسسه مشاوره کنکور رتبه‌لند",
        "subject": f"۸۰ سؤال | ۱۱۷ دقیقه | ۲۱ آذر ۱۴۰۵ | {'نسخه کامل' if variant == 'full' else 'نسخه داوطلب'}",
        "keywords": "رتبه‌لند, Rotbelands, آزمون آزمایشی, دوازدهم تجربی, کنکور, پاسخ‌برگ",
        "creator": "Rotbeland Exam Booklet Builder",
    })
    doc.set_metadata(metadata)
    doc.save(output, garbage=4, deflate=True, deflate_images=True, deflate_fonts=True)
    source.close()
    doc.close()


def validate_output(path: Path, expected_pages: int) -> dict:
    doc = fitz.open(path)
    assert len(doc) == expected_pages, (path, len(doc), expected_pages)
    forbidden = ["دبیرستان استعدادهای", "عالمه مجلسی", "علامه مجلسی", "کد اجرا: نامشخص", "تیزهوشان"]
    all_text = []
    for index, page in enumerate(doc):
        assert abs(page.rect.width - W) < 0.2 and abs(page.rect.height - H) < 0.2
        text = page.get_text()
        all_text.append(text)
        for phrase in forbidden:
            assert phrase not in text, f"Legacy text {phrase!r} remains on page {index + 1} of {path.name}"
    joined = "\n".join(all_text)
    # ReportLab emits shaped Persian glyphs for print; logical Persian brand text
    # remains available in document metadata and bookmarks, while Latin handles
    # and the exam code are directly extractable from page content.
    brand_search_text = joined + "\n" + json.dumps(doc.metadata, ensure_ascii=False) + "\n" + json.dumps(doc.get_toc(), ensure_ascii=False)
    for phrase in ["رتبه", "Rotbelands", DOC_REF]:
        assert phrase in brand_search_text, f"Missing brand marker {phrase} in {path.name}"
    assert len(doc.get_toc()) >= 10
    result = {
        "file": path.name,
        "pages": len(doc),
        "size_bytes": path.stat().st_size,
        "text_characters": len(joined),
        "bookmarks": len(doc.get_toc()),
        "a4": True,
        "legacy_school_identity_found": False,
    }
    doc.close()
    return result


def validate_body_preservation(sanitized_path: Path, output_path: Path,
                               mappings: list[tuple[int, int]]) -> int:
    """Ensure every sanitized source text line survives PDF/XObject assembly."""
    source = fitz.open(sanitized_path)
    output = fitz.open(output_path)
    total_lines = 0
    for output_index, source_index in mappings:
        expected = Counter(line.strip() for line in source[source_index].get_text().splitlines()
                           if line.strip())
        actual = Counter(line.strip() for line in output[output_index].get_text().splitlines()
                         if line.strip())
        missing = expected - actual
        if missing:
            raise ValueError(
                f"Body text lost on source page {source_index + 1} -> output page "
                f"{output_index + 1}: {dict(list(missing.items())[:5])}"
            )
        total_lines += sum(expected.values())
    source.close()
    output.close()
    return total_lines


def render_preview(pdf_path: Path, preview_path: Path, columns=4, thumb_w=310):
    doc = fitz.open(pdf_path)
    thumbs = []
    for index, page in enumerate(doc):
        pix = page.get_pixmap(matrix=fitz.Matrix(0.85, 0.85), alpha=False)
        image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        image.thumbnail((thumb_w, int(thumb_w * 1.415)))
        tile = Image.new("RGB", (thumb_w + 18, image.height + 38), "#E9E7E1")
        tile.paste(image, ((tile.width - image.width) // 2, 26))
        draw = ImageDraw.Draw(tile)
        draw.text((9, 7), f"Page {index + 1}", fill="#17191C")
        thumbs.append(tile)
    rows = math.ceil(len(thumbs) / columns)
    tile_w = max(t.width for t in thumbs)
    tile_h = max(t.height for t in thumbs)
    sheet = Image.new("RGB", (columns * tile_w, rows * tile_h), "#D8D5CE")
    for index, tile in enumerate(thumbs):
        sheet.paste(tile, ((index % columns) * tile_w, (index // columns) * tile_h))
    sheet.save(preview_path, quality=90, optimize=True)
    doc.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Original 23-page exam PDF")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    parser.add_argument("--previews", action="store_true", help="Also render JPG contact sheets to docs/")
    args = parser.parse_args()

    register_fonts()
    source = args.input.expanduser().resolve()
    if not source.exists():
        raise FileNotFoundError(source)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    answers = extract_and_validate_answers(source)

    outputs = {
        "full": args.output_dir / "Rotbeland-Exam-Booklet-Full-1405-09-21.pdf",
        "candidate": args.output_dir / "Rotbeland-Exam-Booklet-Candidate-1405-09-21.pdf",
    }
    report = {
        "document_reference": DOC_REF,
        "questions_validated": 80,
        "detailed_solutions_validated": 80,
        "answer_key_entries_validated": len(answers),
        "answer_key_mismatches": 0,
        "files": [],
    }
    with tempfile.TemporaryDirectory(prefix="rotbeland-exam-") as temp_name:
        temp = Path(temp_name)
        filtered = temp / "filtered.pdf"
        sanitized = temp / "sanitized.pdf"
        strip_legacy_vector_frame(source, filtered)
        sanitize_source(filtered, sanitized)
        clean_doc = fitz.open(sanitized)
        placements = calculate_placements(clean_doc)
        clean_doc.close()
        for variant, output in outputs.items():
            template = temp / f"template-{variant}.pdf"
            mappings = make_template(template, variant, answers, placements)
            assemble_booklet(template, sanitized, output, mappings, placements, variant)
            file_report = validate_output(output, 28 if variant == "full" else 16)
            file_report["source_body_lines_preserved"] = validate_body_preservation(sanitized, output, mappings)
            report["files"].append(file_report)
            if args.previews:
                preview = ROOT / "docs" / f"preview-{variant}.jpg"
                preview.parent.mkdir(parents=True, exist_ok=True)
                render_preview(output, preview)
    report_path = args.output_dir / "build-report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
