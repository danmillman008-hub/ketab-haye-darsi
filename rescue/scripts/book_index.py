"""Page → درس index of the six grade-12 public textbooks.

Why this file exists
--------------------
Up to revision 7 the program labelled every page span from a hand-written table
(`BOOKS` in `build_finals.py`).  That table was a guess and it was wrong:

* «زبان انگلیسی» printed pages 75–99 were called «درس ۴».  Vision 3 has **three**
  lessons — 15–41, 43–69, 71–99 — so 75–99 is the tail of Lesson 3 and «درس ۴»
  does not exist in the book.  Eight boxes carried that invented label.
* «دین و زندگی» was split into 1–26 / 27–60 / 61–79 / 80–104 / 105–136, which
  cuts straight through several lessons.
* «سلامت و بهداشت» was split into 1–100 / 101–184 — two units for a book with
  fourteen lessons.

This module is the replacement: every boundary below was read on the page itself
(`BOOK_AUDIT.md` lists the page that proves each one).

Units
-----
A **unit** is the block the student recognises in the book:

* دین و زندگی  — one درس = its قرائت + ترجمه + متن + اندیشه و تحقیق.
                 Each درس opens on its قرائت page, so a درس ends where the next
                 درس's قرائت starts.
* فارسی        — one درس, from its title page to the page before the next lesson
                 or chapter divider.
* عربی         — one الدَّرس.
* زبان انگلیسی — one Lesson, per the book's own «Map of Vision 3».
* هویت اجتماعی — one درس.  The lesson title is printed at the FOOT of the opening
                 page (the book's layout), so the opener is the page that ends
                 with the lesson name.
* سلامت و بهداشت — one درس.  The title is printed at the top of the opener.

Page numbers are the numbers **printed** on the page, not the PDF page index.
`pdf_offset` is constant per book and satisfies

    printed_page = pdf_page_index - pdf_offset

so that «ص۱۲» can be opened at PDF page `12 + pdf_offset`.  Drive folder «نهایی».
"""
from __future__ import annotations

FA = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')

BOOK_INDEX = {
    'دین و زندگی': {
        'code': 'C112204',
        'pdf_pages': 144,
        'pdf_offset': 5,              # printed 4 → pdf index 9
        'last_printed': 137,
        'units': [
            (4, 15, 'درس ۱: هستی'),
            (16, 27, 'درس ۲: یگانۀ بی‌همتا'),
            (28, 39, 'درس ۳: توحید و سبک زندگی'),
            (40, 49, 'درس ۴: فقط برای تو'),
            (50, 61, 'درس ۵: قدرت پرواز'),
            (62, 77, 'درس ۶: سنّت‌های خداوند در زندگی'),
            (78, 91, 'درس ۷: بازگشت'),
            (92, 105, 'درس ۸: زندگی در دنیای امروز و عمل به احکام الهی'),
            (106, 123, 'درس ۹: پایه‌های استوار'),
            (124, 136, 'درس ۱۰: تمدّن جدید و مسئولیت ما'),
        ],
        # pages that belong to no lesson, with what they are
        'non_lesson': {
            1: 'فهرست', 2: 'بخش یکم: تفکّر و اندیشه (صفحهٔ عنوان بخش)', 3: 'پیشگفتار',
            76: 'بخش دوم: در مسیر (صفحهٔ عنوان بخش)', 77: 'سخنی با دبیران',
            137: 'منابع و اعتبارسنجی',
        },
        'sections': [(2, 75, 'بخش یکم: تفکّر و اندیشه'), (76, 136, 'بخش دوم: در مسیر')],
        'source': 'the ten قرائت pages (ص۴، ۱۶، ۲۸، ۴۰، ۵۰، ۶۲، ۷۸، ۹۲، ۱۰۶، ۱۲۴) — '
                  'each درس opens with its own قرائت',
    },
    'فارسی': {
        'code': 'C112201',
        'pdf_pages': 184,
        'pdf_offset': -1,             # printed 7 → pdf index 6
        'last_printed': 183,
        'units': [
            (12, 18, 'درس ۱: شکرِ نعمت'),
            (19, 24, 'درس ۲: مست و هُشیار'),
            (26, 31, 'درس ۳: آزادی'),
            (32, 35, 'درس ۴: درس آزاد (ادبیات بومی) ۱'),
            (36, 46, 'درس ۵: دماوندیه'),
            (48, 53, 'درس ۶: نی‌نامه'),
            (54, 60, 'درس ۷: در حقیقت عشق'),
            (62, 71, 'درس ۸: از پاریز تا پاریس'),
            (72, 84, 'درس ۹: کویر'),
            (86, 89, 'درس ۱۰: فصل شکوفایی'),
            (90, 100, 'درس ۱۱: آن شب عزیز'),
            (102, 110, 'درس ۱۲: گذر سیاوش از آتش'),
            (111, 120, 'درس ۱۳: خوانِ هشتم'),
            (122, 130, 'درس ۱۴: سی‌مرغ و سیمرغ'),
            (131, 133, 'درس ۱۵: درس آزاد (ادبیات بومی) ۲'),
            (134, 150, 'درس ۱۶: کباب غاز'),
            (152, 156, 'درس ۱۷: خندۀ تو'),
            (157, 165, 'درس ۱۸: عشق جاودانی'),
        ],
        'non_lesson': {
            7: 'پیشگفتار', 10: 'ستایش', 11: 'فصل ۱: ادبیات تعلیمی', 25: 'فصل ۲: ادبیات پایداری',
            47: 'فصل ۳: ادبیات غنایی', 61: 'فصل ۴: ادبیات سفر و زندگی',
            85: 'فصل ۵: ادبیات انقلاب اسلامی', 101: 'فصل ۶: ادبیات حماسی',
            121: 'فصل ۷: ادبیات داستانی', 151: 'فصل ۸: ادبیات جهان',
            166: 'واژه‌نامه', 180: 'کتاب‌نامه',
        },
        'sections': [(11, 24, 'فصل ۱'), (25, 46, 'فصل ۲'), (47, 60, 'فصل ۳'),
                     (61, 84, 'فصل ۴'), (85, 100, 'فصل ۵'), (101, 120, 'فصل ۶'),
                     (121, 150, 'فصل ۷'), (151, 165, 'فصل ۸')],
        'source': 'the book\'s own فهرست (pdf 4–5) plus each lesson\'s title page',
    },
    'عربی': {
        'code': 'C112206',
        'pdf_pages': 80,
        'pdf_offset': 11,             # printed 3 → pdf index 14
        'last_printed': 65,
        'units': [
            (1, 16, 'الدَّرسُ الأوّل: الدّينُ وَ التَّدَيُّن'),
            (17, 32, 'الدَّرسُ الثّاني: مَکَّةُ الْمُکَرَّمَةُ وَ الْمَدينَةُ الْمُنَوَّرَة'),
            (33, 48, 'الدَّرسُ الثّالِث: اَلْکُتُبُ طَعامُ الْفِکْر'),
            (49, 65, 'الدَّرسُ الرّابِع: اَلْفَرَزْدَق'),
        ],
        'non_lesson': {},
        'sections': [],
        'source': 'the book\'s own اَلْفِهْرِس (pdf 4): الدَّرس ۱ ص۱، ۲ ص۱۷، ۳ ص۳۳، ۴ ص۴۹ — '
                  'the only book whose فهرست agreed with the old table',
    },
    'زبان انگلیسی': {
        'code': 'C112230',
        'pdf_pages': 104,
        'pdf_offset': -1,             # printed 14 → pdf index 13
        'last_printed': 99,
        'units': [
            (15, 42, 'Lesson 1: Sense of Appreciation'),
            (43, 70, 'Lesson 2: Look it Up!'),
            (71, 99, 'Lesson 3: Renewable Energy'),
        ],
        'non_lesson': {14: 'cover of Lesson 1'},
        'sections': [],
        'source': 'the book\'s own «Map of Vision 3» (pdf 9–11): '
                  '«Lesson 1: Sense of Appreciation (15-41)», '
                  '«Lesson 2: Look it Up! (43-69)», «Lesson 3: Renewable Energy (71-99)»',
        'note': 'THREE lessons only — the old table invented a «درس ۴» for ص۷۵–۹۹',
    },
    'هویت اجتماعی': {
        'code': 'C112220',
        'pdf_pages': 104,
        'pdf_offset': 7,              # printed 1 → pdf index 8
        'last_printed': 95,
        'units': [
            (2, 7, 'درس ۱: کنش‌های ما'),
            (8, 16, 'درس ۲: پدیده‌های اجتماعی'),
            (17, 24, 'درس ۳: جامعه و فرهنگ (جهان اجتماعی)'),
            (25, 33, 'درس ۴: ارزیابی فرهنگ‌ها'),
            (34, 43, 'درس ۵: هویت'),
            (44, 52, 'درس ۶: بازتولید هویت اجتماعی'),
            (53, 61, 'درس ۷: تحوّلات هویتی جامعه'),
            (62, 71, 'درس ۸: بُعد فرهنگی هویت ایران'),
            (72, 82, 'درس ۹: بُعد سیاسی هویت ایران'),
            (83, 91, 'درس ۱۰: ابعاد جمعیتی و اقتصادی هویت ایران'),
        ],
        'non_lesson': {1: 'اهداف کتاب', 92: 'منابع', 93: 'منابع', 94: 'اعتبارسنجی',
                       95: 'اعتبارسنجی'},
        'sections': [],
        'source': 'the lesson title is printed at the FOOT of each opening page: '
                  'ص۸ «درس دوم»، ۱۷ «درس سوم»، ۲۵ «درس چهارم»، ۳۴ «درس پنجم»، '
                  '۴۴ «… ششم درس»، ۵۳ «هفتم درس»، ۶۲ «هشتم درس»، ۷۲ «نهم درس»، '
                  '۸۳ «درس دهم»',
    },
    'سلامت و بهداشت': {
        'code': 'C112268',
        'pdf_pages': 192,
        'pdf_offset': 5,              # printed 4 → pdf index 9
        'last_printed': 186,
        'units': [
            (3, 11, 'درس ۱: سلامت چیست؟'),
            (12, 18, 'درس ۲: سبک زندگی سالم'),
            (19, 32, 'درس ۳: برنامۀ غذایی سالم'),
            (33, 39, 'درس ۴: کنترل وزن و تناسب اندام'),
            (40, 48, 'درس ۵: بهداشت و ایمنی مواد غذایی'),
            (49, 66, 'درس ۶: بیماری‌های غیرواگیر'),
            (67, 78, 'درس ۷: بیماری‌های واگیردار'),
            (79, 100, 'درس ۸: بهداشت فردی'),
            (101, 110, 'درس ۹: بهداشت ازدواج و فرزندآوری'),
            (111, 128, 'درس ۱۰: بهداشت روان'),
            (129, 138, 'درس ۱۱: مصرف دخانیات و الکل'),
            (139, 156, 'درس ۱۲: اعتیاد و عوارض آن'),
            (157, 171, 'درس ۱۳: پیشگیری از اختلالات عضلانی‑اسکلتی (کمردرد)'),
            (172, 184, 'درس ۱۴: پیشگیری از حوادث خانگی'),
        ],
        'non_lesson': {1: 'فهرست', 2: 'فصل ۱: سلامت', 185: 'منابع', 186: 'اعتبارسنجی'},
        'sections': [(2, 18, 'فصل ۱'), (19, 48, 'فصل ۲'), (49, 78, 'فصل ۳'),
                     (79, 128, 'فصل ۴'), (129, 156, 'فصل ۵'), (157, 184, 'فصل ۶')],
        'source': 'the book\'s own فهرست (pdf 3) — its page digits are printed out of '
                  'order, so every start was confirmed on the page itself: '
                  'ص۳، ۱۲، ۱۹، ۳۳، ۴۰، ۴۹، ۶۷، ۷۹، ۱۰۱، ۱۱۱، ۱۲۹، ۱۳۹، ۱۵۷، ۱۷۲',
    },
}

# The old hand-written table, kept only so BOOK_AUDIT.md can show what changed.
LEGACY_BOOKS = {
    'دین و زندگی': [(1, 26, 'درس ۱–۲'), (27, 60, 'درس ۳–۵'), (61, 79, 'درس ۶'),
                    (80, 104, 'درس ۷–۸'), (105, 136, 'درس ۹–۱۰')],
    'فارسی': [(1, 59, 'درس ۱–۷'), (60, 85, 'درس ۸–۹'), (86, 110, 'درس ۱۰–۱۲'),
              (111, 165, 'درس ۱۳–۱۸')],
    'عربی': [(1, 32, 'درس ۱–۲'), (33, 48, 'درس ۳'), (49, 64, 'درس ۴')],
    'زبان انگلیسی': [(1, 59, 'درس ۱–۲'), (60, 74, 'درس ۳'), (75, 99, 'درس ۴')],
    'هویت اجتماعی': [(1, 43, 'درس ۱–۵'), (44, 90, 'درس ۶–۱۰')],
    'سلامت و بهداشت': [(1, 100, 'درس ۱–۸'), (101, 184, 'درس ۹–۱۴')],
}


def fa(x):
    return str(x).translate(FA)


def unit_at(book, page):
    """The unit containing a printed page, or None outside every lesson."""
    for lo, hi, title in BOOK_INDEX[book]['units']:
        if lo <= page <= hi:
            return lo, hi, title
    return None


def units_in(book, a, b):
    """Every unit a printed span touches, with the part of the span inside it."""
    out = []
    for lo, hi, title in BOOK_INDEX[book]['units']:
        x, y = max(a, lo), min(b, hi)
        if x <= y:
            out.append((x, y, title))
    return out


def page_kind(book, page):
    """'lesson' | 'non-lesson' | 'missing' for a printed page."""
    if unit_at(book, page):
        return 'lesson'
    if page in BOOK_INDEX[book].get('non_lesson', {}):
        return 'non-lesson'
    if 1 <= page <= BOOK_INDEX[book]['last_printed']:
        return 'missing'
    return 'missing'


# Pages that carry no lesson text at all (chapter dividers, prefaces, the
# واژه‌نامه): {book: {printed page: title}}. A reading box must never begin or
# end on one of these — otherwise its label hides an empty page behind the
# name of a lesson the student does not actually read there.
NON_LESSON = {b: {int(k): v for k, v in m.get('non_lesson', {}).items()}
              for b, m in BOOK_INDEX.items()}


def label(book, a, b):
    """«درس ۱: شکرِ نعمت؛ ص۱۲–۱۸ · درس ۲: مست و هُشیار؛ ص۱۹–۲۰»

    When the span lies inside ONE lesson the full span is printed, even if it
    starts or ends on a page that is not part of a lesson (a chapter divider):
    the student reads ص۹۸–۱۰۱ as one sitting, so the box must say ۹۸–۱۰۱.
    """
    parts = units_in(book, a, b)
    if not parts:
        return f'ص{fa(a)}–{fa(b)}'
    if len(parts) == 1:
        rng = f'ص{fa(a)}' if a == b else f'ص{fa(a)}–{fa(b)}'
        return f'{parts[0][2]}؛ {rng}'
    out = []
    for x, y, title in parts:
        rng = f'ص{fa(x)}' if x == y else f'ص{fa(x)}–{fa(y)}'
        out.append(f'{title}؛ {rng}')
    return ' · '.join(out)


def pdf_page(book, printed):
    """0-based PDF page index where a printed page lives."""
    return printed + BOOK_INDEX[book]['pdf_offset']
