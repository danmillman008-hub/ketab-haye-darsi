"""لایهٔ «دروس نهایی» برای برنامهٔ چتر نجات — همان انجینِ finals-public.

کپی وفادارانهٔ `دوازدهم/finals-public/build_finals.py` با سه تفاوت که به
برنامهٔ چتر نجات مربوط می‌شوند:

  ۱. ورودی: `data/program.json` (همان برنامهٔ اصلی)؛ خروجی:
     `data/program-finals.json` — یک لایهٔ موازی، بدون دست‌زدن به برنامه.
  ۲. پنجره‌ها طبق تصمیم کاربر (دی‌ماهِ خودِ برنامه، نه مهرِ ماز):
       مرحلهٔ ۴ (نیمهٔ اول)   ۲۱ آذر → ۲۱ دی    «همون دی رو بندازی روی شروع برنامه»
       مرحلهٔ ۵ (نیمهٔ دوم)   ۲۲ دی → ۲۹ اسفند  «بعد دی تا اسفند نیمهٔ دوم»
       مرحلهٔ ۸ (کل کتاب)  بعد از ۲۹ اسفند → ۳۰ اردیبهشت «فروردین و اردیبهشت، از اول تا آخر»
     مراحل ۱ و ۳ (مهر–آذر) و مرحلهٔ ۹ (خرداد) در این لایه نیستند.
  ۳. فقط برنامه‌های تاریخ‌دارِ دارای روز وارد لایه می‌شوند؛ ۲۰ آذر (بدون
     پنجره)، جامع سوم (پنجرهٔ نهایی تمام شده) و ۳ جامعِ بی‌تاریخ باکسی
     نمی‌گیرند و فایلی از این لایه ندارند.

منطق زمان‌بندی **دست‌نخورده** از همان فایل آمده است: سقف ۱۲ ساعت، ۱۵ صفحه =
۱ ساعت، حداکثر ۳ ساعت در باکس، یک باکس از هر کتاب در هر روز، ترجیح روزهای
۷ ساعته (جریمهٔ ۴۰۰)، توزیع min-cost max-flow، و هیچ باکسِ مرور/جمع‌بندی.

اجرا:  _scratch/venv/bin/python scripts/build_finals.py
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from math import ceil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'program-finals.json'

FA = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')
TITLE = 'دروس نهایی'
# **revision 18.** The owner's yardstick: **۱۵ صفحه = ۱ ساعت** (it used to be
# ۷). Everything below is expressed in that yardstick, so the number of hours a
# box prints is `round(صفحه ÷ ۱۵)` and a box is ۱۵–۴۴ صفحه wide (۱–۳ ساعت).
PAGES = 15                # printed pages in one hour of study
MAX_BOX = 44              # a box bigger than this is not one sitting any more
# A box may be cut narrower than the nominal ۱۵ صفحه when a stage's window has
# far more free cells than its pages need. With ۱۵ صفحه an hour, one hour is
# worth a sensible minimum box; anything smaller is not worth a sheet cell.
BOX_MIN_PAGES = 6
# The student's ceiling is now **۱۲ ساعت a day, not ۱۰** («سقف ده ساعت را بشکن»).
# A day of the weekly sheet has six cells and the main plan already fills four or
# five of them; one cell is left, and **one finals box goes in it**. So the room a
# day has is measured in *hours*, not in boxes: `DAY_CEILING − base_hours`. A box
# is `PAGES_PER_HOUR` pages an hour, so a row with more pages than its window's
# free hours can take gets bigger boxes (2 or 3 hours in one cell) instead of a
# ۲۶-page box in one hour — that was the real cause of the «۲۶ صفحه در یک باکس»
# complaint, not the ۱۰-hour rule alone.
DAY_CEILING = 12
CELLS = 6
PAGES_PER_HOUR = 15       # the owner's yardstick (revision 18)
HOURS_PER_CELL = 3        # a finals cell holds up to 3 hours of work
MAX_BOX_HOURS = 3         # … so no box is bigger than 3 hours
PER_CELL = 2              # boxes that may share one cell on the printed sheet


# MAZ prints five stages that are **جمع‌بندی** (consolidation), not new material:
#
#   «مرحله چهارم زودبیست: جمع‌بندی نیم‌سال اول — تمرین واقعی برای امتحانات دی»
#   «مرحله پنجم  زودبیست: جمع‌بندی تشریحی دروس عمومی»
#   «مرحله هشتم  زودبیست: جمع‌بندی تشریحی نیم‌سال دوم — دروس عمومی»
#
# In a consolidation window the student reads the budget's pages once and the
# plan puts **no review box inside that window at all** — the window itself is
# the review. That is the student's instruction («دی ماه جمع‌بندی، مرور نمی‌خواهد»)
# and it is what MAZ says on the page.
CONSOLIDATE = {'۴', '۵', '۸'}
# ...but since revision 13 no box of this layer is ever labelled جمع‌بندی either:
# the label on a study box is the lesson it reads. CONSOLIDATE stays because the
# windows tell the scheduler where MAZ stops asking for new material.

# There is no review in this layer any more, so there is no «هفتهٔ بعد» rule to
# honour: every box is a first read of a page (revision 13).

# The five زودبیست windows, as printed on pages 3–8 of the MAZ PDF:
#   ۱  مهر–آبان   ۴ مهر – ۲۵ آبان      شروع جمع‌بندی تشریحی دروس عمومی
#   ۲  آذر        ۲۹ آبان – ۱۵ آذر     دروس اختصاصی (هم‌سو با آزمون اصلی)
#   ۳  آذر        ۱۹ – ۲۹ آذر          جمع‌بندی تشریحی دروس عمومی
#   ۴  دی         ۱ – ۱۸ دی            جمع‌بندی نیم‌سال اول
#   ۵  اسفند      ۵ – ۱۳ اسفند          جمع‌بندی تشریحی دروس عمومی
#   ۶  اسفند      ۱۶ – ۲۴ اسفند        دروس اختصاصی
#   ۷  اردیبهشت   ۵ – ۱۱ اردیبهشت       دروس اختصاصی
#   ۸  اردیبهشت   ۱۵ – ۲۹ اردیبهشت      دروس عمومی
#   ۹  خرداد      ۱ خرداد – ۴ تیر       آزمون‌های جامع
#
# In a جمع‌بندی window the plan writes **no review box**: the window is itself the
# review («دی ماه جمع‌بندی، مرور نمی‌خواهد» — the student's instruction).
WINDOWS = [('۴', '1405-09-29', '1405-10-18'),
           ('۵', '1405-10-25', '1405-12-13'),
           ('۷+۸', '1405-12-13', '1406-02-29'),
           ('۹', '1406-02-29', '1406-04-30')]

PUBLIC = ['دین و زندگی', 'فارسی', 'عربی', 'زبان انگلیسی', 'هویت اجتماعی', 'سلامت و بهداشت']


def fa(x):
    return str(x).translate(FA)


# The real page → درس index of each textbook, read out of the six PDFs (Drive
# folder «نهایی»).  Revision 8 replaced the hand-guessed table that used to live
# here; the guess invented a «درس ۴» for زبان (the book has three lessons) and cut
# through several lessons of دین.  See book_index.py and BOOK_AUDIT.md.
from book_index import (BOOK_INDEX, NON_LESSON, label as book_label, page_kind,
                        units_in as BI_units_in)

BOOKS = {b: [(lo, hi, t) for lo, hi, t in m['units']] for b, m in BOOK_INDEX.items()}

BOOK_END = {b: m['last_printed'] for b, m in BOOK_INDEX.items()}

# The span of each public book that MAZ's budget actually covers — the first and
# last page any of the 24 rows asks for. مرحله ۹ re-reads **this**, not the
# front matter and not the page after the last lesson.
BUDGET_SPAN = {
    'دین و زندگی': (6, 136), 'فارسی': (12, 165), 'عربی': (1, 64),
    'زبان انگلیسی': (15, 99), 'هویت اجتماعی': (2, 90), 'سلامت و بهداشت': (3, 184),
}

# The MAZ «زودبیست» budget, exactly as the 8-page PDF prints it.
#
# Rows are (stage, the day MAZ names for that subject, subject, first, last).
# **The third field used to be the exam date for every row of a stage; it is
# not.** Each subject has its own day on MAZ's table, and that day is the
# deadline for that subject (page 3: دین ۱۹ آبان، زبان ۲۱، فارسی ۲۳، عربی ۲۵).
# Reading it as «all four are due on ۲۵ آبان» put زبان and عربی after their own
# MAZ days in the old build.
#
# Rows repeat earlier pages on purpose (stage 3 فارسی «۱۲ تا ۵۹» includes stage
# 1's 12–31); the scheduler reads forward and never re-reads a page it has read.
STAGES = [
    ('۱', '1405-08-19', 'دین و زندگی', 6, 26),
    ('۱', '1405-08-21', 'زبان انگلیسی', 15, 33),
    ('۱', '1405-08-23', 'فارسی', 12, 31),
    ('۱', '1405-08-25', 'عربی', 1, 16),
    ('۳', '1405-09-19', 'زبان انگلیسی', 15, 51),
    ('۳', '1405-09-22', 'فارسی', 12, 59),
    ('۳', '1405-09-24', 'دین و زندگی', 6, 60),
    ('۳', '1405-09-29', 'عربی', 1, 24),
    # مرحله ۴ (دی) — **this table has no تاریخ column at all** (page 5 prints a
    # single «دروس» column). Its only date is the header sentence: «آزمون‌های
    # تمام دروس اختصاصی و عمومی از تاریخ ۱ تا ۱۸ دی‌ماه … فعال هستند». So the
    # deadline of every row of this stage is ۱۸ دی — not ۲۵, which was the date
    # of the نوبت اول exam, not of this table. See MAZ_SOURCE.md ص۵.
    ('۴', '1405-10-18', 'عربی', 1, 32),
    ('۴', '1405-10-18', 'زبان انگلیسی', 15, 59),
    ('۴', '1405-10-18', 'هویت اجتماعی', 2, 42),
    ('۴', '1405-10-18', 'سلامت و بهداشت', 3, 100),
    ('۴', '1405-10-18', 'فارسی', 12, 83),
    ('۴', '1405-10-18', 'دین و زندگی', 6, 74),
    # مرحله ۵ — five days, five subjects, one date each (۵، ۹، ۱۱ و ۱۳ اسفند).
    ('۵', '1405-12-05', 'دین و زندگی', 80, 104),
    ('۵', '1405-12-09', 'عربی', 33, 48),
    ('۵', '1405-12-11', 'زبان انگلیسی', 60, 74),
    ('۵', '1405-12-13', 'فارسی', 86, 110),
    # مرحله ۸ — six dates (۱۵، ۱۸، ۲۱، ۲۵، ۲۷ و ۲۹ اردیبهشت).
    ('۸', '1406-02-15', 'دین و زندگی', 80, 136),
    ('۸', '1406-02-18', 'عربی', 33, 64),
    ('۸', '1406-02-21', 'فارسی', 86, 165),
    ('۸', '1406-02-25', 'زبان انگلیسی', 60, 99),
    ('۸', '1406-02-27', 'هویت اجتماعی', 44, 90),
    ('۸', '1406-02-29', 'سلامت و بهداشت', 101, 184),
]

# The study window of a stage opens when the previous stage's exam is over.
# پنجره‌های لایهٔ چتر نجات — تصمیم کاربر: دیِ خودِ برنامه جای مهر را می‌گیرد.
STAGE_ORDER = ['۴', '۵', '۸']
STAGE_EXAM = {s: e for s, e, *_ in STAGES}
STAGE_OPEN = {'۱': '1405-07-04', '۳': '1405-08-25', '۴': '1405-09-20',
              '۵': '1405-10-21', '۸': '1405-12-29', '۹': '1406-02-29'}
# پنجره‌های سه بلوک لایه (روزِ اولِ پنجره باز است، روزِ آخر بسته):
#   ۴  ۲۱ آذر → ۲۱ دی        نیمهٔ اول، لنگرگاهِ شروعِ برنامه («همون دی روی شروع»)
#   ۵  ۲۲ دی → ۲۹ اسفند      نیمهٔ دوم («بعد دی تا اسفند»)
#   ۸  بعد از ۲۹ اسفند → ۳۰ اردیبهشت  کل کتاب، از اول تا آخر («فروردین و اردیبهشت»)
BLOCK_OPEN = {'۴': '1405-09-20', '۵': '1405-10-21',
              '۸': '1405-12-29', '۹': '1406-02-29'}
BLOCK_CLOSE = {'۴': '1405-10-21', '۵': '1405-12-29',
               '۸': '1406-02-30', '۹': '1406-04-03'}
ROLLUP_STAGE = '۹'
ROLLUP_DEADLINE = '1406-04-03'
WIN_OPEN = STAGE_OPEN
# The last day a stage's pages may be read. Identical to the per-subject
# deadline except in a جمع‌بندی window: there the whole window is one block, so
# a row may finish anywhere before the stage's own last day.
LANE_CLOSE = {'۴': '1405-10-18', '۵': '1405-12-13', '۸': '1406-02-29'}
BOOK_START = {'دین و زندگی': 6, 'فارسی': 12, 'عربی': 1, 'زبان انگلیسی': 15,
              'هویت اجتماعی': 2, 'سلامت و بهداشت': 3}


def segment(book, a, b):
    """The درس (or lessons) that really occupy printed pages a–b."""
    return book_label(book, a, b)


def base_boxes(day):
    """The approved boxes of a day, without the old generic finals boxes."""
    return [b for b in day['boxes'] if b.get('subject') != TITLE]


def load():
    """برنامه‌های تاریخ‌دارِ دارای روز — ترتیب فایل = ترتیب تقویم (صعودی)."""
    prog = json.loads((ROOT / 'data' / 'program.json').read_text(encoding='utf-8'))
    metas = {p['label']: p for p in prog['programs']
             if not p.get('undated') and p.get('days')}
    return list(metas), metas


def calendar(ids, metas):
    """Every week-block of every file, in date order — the whole 234-day plan."""
    weeks = []
    for pid in ids:
        meta = metas[pid]
        for wi in range(meta['weeks']):
            days = []
            for d in meta['days'][wi * 6:(wi + 1) * 6]:
                base = base_boxes(d)
                used_h = sum(b.get('hours') or 0 for b in base)
                # every finals box is 1 hour, so the room a day has is simply
                # the ceiling minus what the main plan already put on it
                # one finals box per free cell of the sheet. Two boxes in one
                # cell were tried and the rendered cell clipped the second one,
                # so the cell budget stays honest: what fits is what prints.
                cells = max(0, CELLS - len(base))
                # hours of finals work the day can still take; `cells` is also
                # the number of finals boxes it can hold (one per free cell)
                room = max(0, min(DAY_CEILING - used_h, HOURS_PER_CELL * cells))
                days.append(dict(iso=d['iso'], date=d['date'], name=d['name'],
                                 base_boxes=len(base), base_hours=used_h,
                                 capacity=room, cells=max(1, cells),
                                 max_boxes=max(1, cells), boxes=[]))
            weeks.append(dict(pid=pid, index=wi, label=meta['week_meta'][wi]['label'],
                              friday=meta['week_meta'][wi].get('friday'), days=days))
    weeks.sort(key=lambda w: w['days'][0]['iso'])
    return weeks


def split_range(a, b, n):
    """Cut pages a..b into n ranges of nearly equal size, in order."""
    total = b - a + 1
    out, p = [], a
    for i in range(n):
        size = total // n + (1 if i < total % n else 0)
        if size <= 0:
            continue
        out.append((p, p + size - 1))
        p += size
    return out


def _gap(iso1, iso2):
    """Calendar days between two synthetic ISO dates of the plan."""
    from datetime import date
    a = date(*map(int, iso1.split('-')))
    b = date(*map(int, iso2.split('-')))
    return (b - a).days




def build(grown=None, retry=0):
    """Stage-window scheduler, revision 16.

    1. **Each book has its own line of days**, exactly as MAZ prints it: a row
       owns the days from the window's first day to the day before *its own* MAZ
       day (دین ۱۹ آبان، زبان ۲۱، فارسی ۲۳، عربی ۲۵ …). Nothing is collapsed to
       one date per stage.
    2. A row is cut into equal boxes of about `PAGES` pages and box i of n goes
       to day round(i·(line−1)/(n−1)) of that book's line: the read walks from
       the window's first day to its last, in reading order, one box a day.
    3. **A day's ceiling is ۱۲ ساعت now, not ۱۰** («سقف ده ساعت را بشکن»). A day
       takes as many finals boxes as are left of that ceiling after the main
       plan's own boxes, so no box ever has to swallow ۲۶ pages to fit a window.
    4. Nothing is invented: no review box, no جمع‌بندی box. One box = one read.
    """
    ids, metas = load()
    weeks = calendar(ids, metas)

    days_all = [(t, i, d) for t, w in enumerate(weeks) for i, d in enumerate(w['days'])]
    where = {d['iso']: (t, i) for t, i, d in days_all}

    # ---- 1) what each row owes, and the day it owes it --------------------
    # **Every row is read in full, from its first page.** MAZ's rows overlap on
    # purpose: مرحله ۴ (دی) starts each book again at its first budgeted page
    # («در دی ماه باید همه درس‌ها از اول تا بودجه‌بندی خوانده شود») and مرحله ۸
    # repeats مرحله ۵'s pages. Deduping them — what revisions 11–13 did — is
    # exactly why دی looked like «a review of a few pages» instead of the whole
    # half-year read once, end to end.
    rows = defaultdict(lambda: defaultdict(list))     # stage -> book -> [(a,b,deadline)]
    for st, dl, book, a, b in STAGES:
        rows[st][book].append((a, b, dl))
    # **revision 21 — the student's structure, which now outranks MAZ.**
    #
    # محتوا (کدام درس در نیمهٔ اول است) از جدول دیِ ماز می‌آید؛ پنجره‌ها
    # (BLOCK_OPEN/BLOCK_CLOSE، سطح ماژول) از تقویمِ خودِ برنامه می‌آیند.

    # ---- the three passes -------------------------------------------------
    # HALF = where each book's first half ends. Taken from MAZ's دی table, which
    # is the only place the publisher draws that line (دین ص۷۴، فارسی ۸۳،
    # عربی ۳۲، زبان ۵۹، هویت ۴۲، سلامت ۱۰۰).
    HALF = {book: b for st, dl, book, a, b in STAGES if st == '۴'}
    for book in PUBLIC:
        lo, hi = BUDGET_SPAN[book]
        mid = HALF[book]
        # نیمهٔ اول (محتوای دیِ ماز) — تا پایان پنجرهٔ ۴
        rows['۴'][book] = [(lo, mid, '1405-10-21')]
        # نیمهٔ دوم — تا پایان پنجرهٔ ۵
        rows['۵'][book] = [(mid + 1, hi, '1405-12-29')]
        # کل کتاب، از اول تا آخر — تا پایان پنجرهٔ ۸
        rows['۸'][book] = [(lo, hi, '1406-02-30')]

    booked = defaultdict(list)        # iso -> [(book, a, b, stage, hours)]
    for stage in STAGE_ORDER:
        if stage not in rows:
            continue
        mine = [(b, r) for b, rs in rows[stage].items() for r in rs]
        close = max(r[2] for _, r in mine)
        open_ = BLOCK_OPEN.get(stage, STAGE_OPEN[stage])
        close = max(close, BLOCK_CLOSE.get(stage, close))
        win = [d for t, i, d in days_all if open_ < d['iso'] <= close]
        if not win:
            raise AssertionError(f'stage {stage}: empty window')
        free_h = {d['iso']: d['capacity'] for d in win}     # free hours
        free_c = {d['iso']: d['cells'] for d in win}        # free sheet cells
        total_pages = sum(r[1] - r[0] + 1 for rs in rows[stage].values() for r in rs)
        ndays = len(win)
        slots = sum(free_c.values())

        # ---- a) how many boxes the window can really carry ---------------
        # **revision 17.** Revisions 11–16 cut every row into as many boxes as
        # its pages needed (one box ≈ ۷ صفحه) and then *hoped* the window had
        # room. When it did not, the surplus boxes were dropped **silently**:
        # that is why ۱۹–۲۸ دی had no box at all and why the ۷-hour days were
        # left empty while ۱۰-hour days were pushed to ۱۲. The number of boxes
        # a stage gets is therefore now fixed by the window, not by the pages:
        #
        #   boxes(book) = the free **cells** of that book's own line, spread
        #                 over the whole line
        #
        # and the pages are cut into exactly that many pieces, so a bigger row
        # gets bigger boxes (never more boxes than the sheet can hold) and a
        # short row keeps its small ones. No page is ever dropped.
        def line_of(dl):
            """The days a book may use: the window's first day to the day
            before its own MAZ day."""
            return [j for j, d in enumerate(win) if d['iso'] < dl]

        def boxes_for(num=None):
            """Cut every row into `num` boxes — one per free cell of its line.

            **revision 18 (۱۵ صفحه = ۱ ساعت).** The yardstick decides how wide
            a box *should* be, not how many boxes there are. Cutting a row into
            `ceil(total / ۱۵)` boxes was wrong twice over: it made boxes of ۱۰
            pages (two thirds of an hour, printed as ۱ ساعت) and it left their
            lines' cells unused, so ۱۴۴ days of the year had no finals box.

            Now the row is cut to the **cells of its own line** (never more than
            two a day), and the printed hours come out of the pages:
            `hours = round(pages / ۱۵)`, capped at ۳.
            """
            out = []
            for book, rs in rows[stage].items():
                total = sum(b - a + 1 for (a, b, _) in rs)
                line = line_of(rs[0][2])
                if isinstance(num, dict):
                    n = max(1, num.get(book, 1))
                elif num:
                    n = num
                else:
                    n = max(1, min(len(line) * PER_CELL, ceil(total / PAGES)))
                for (ra, rb) in split_range(rs[0][0], rs[-1][1], n):
                    pg = rb - ra + 1
                    out.append(dict(book=book, a=ra, b=rb, dl=rs[0][2],
                                    hrs=max(1, min(HOURS_PER_CELL,
                                                   round(pg / PAGES)))))
            out.sort(key=lambda x: (x['dl'], PUBLIC.index(x['book']), x['a']))
            return out

        def fits(num=None):
            """Spread **all** the stage's boxes evenly over its window.

            Revision 17 places per book, not per book-slot guess: every box of
            the stage is given a rank `k` in reading order (books merged by
            their own progress through their row) and the day

                `round(k·(days−1)/(N−1))`

            of the window. So the stage's boxes walk the window from its first
            day to its last, one by one, and **no week can be skipped** — the
            bug «هفتهٔ آخر دی خالی است» came from placing each book on its own
            slots, which all collided on the same few days.

            Then:

            * a box never lands after its own book's MAZ day;
            * among the free days near its target the **lightest** wins
              (۷ ساعت → ۸ → ۹ → ۱۰), so the ۷-hour days stop being empty;
            * a book's boxes are handed out in reading order.
            """
            boxes = boxes_for(num)
            # a row of ۹۸ pages over ۱۶ days wants ۷ boxes (۱۵ صفحه = ۱ ساعت),
            # but the sheet only has ۲۴ cells for all six books; the cut is
            # narrowed here and the caller retries with fewer boxes, so a box
            # gets bigger instead of a page being dropped
            by_book = defaultdict(list)
            for x in boxes:
                by_book[x['book']].append(x)
            want = {b: len(v) for b, v in by_book.items()}
            pages = {b: sum(x['b'] - x['a'] + 1 for x in v) for b, v in by_book.items()}
            total_pages = sum(pages.values())
            # **how many boxes may this stage have at all?** one per free
            # cell, and no more than the pages need at ۱۵ صفحه a hour.
            # Beyond that the boxes simply get thicker (up to ۳ hours).
            # the cells that can actually take a box: a book may only use the
            # days *before* its own MAZ day, so the window's last day is not
            # free for a book whose deadline is that day
            usable = sum(start_c[win[x]['iso']]
                         for x in range(len(win))
                         if any(win[x]['iso'] < v[0]['dl'] for v in by_book.values()))
            # each book can take at most one box a day, so a book's boxes are
            # bounded by the days of its own line too
            per_book_cap = sum(min(len(line_of(v[0]['dl'])), len(v))
                               for v in by_book.values())
            cap = min(usable, ceil(total_pages / PAGES), per_book_cap)
            if sum(want.values()) > cap:
                # **largest-remainder split.** The boxes are dealt out in
                # proportion to the pages of each book, one at least each,
                # so no book takes three cells for ۳۲ pages while another
                # sits on ۹۸ pages with one box.
                base = {b: max(1, int(cap * pages[b] / total_pages)) for b in pages}
                rest = cap - sum(base.values())
                order = sorted(pages, key=lambda b: -(cap * pages[b] / total_pages
                                                      - int(cap * pages[b] / total_pages)))
                i = 0
                while rest > 0 and order:
                    base[order[i % len(order)]] += 1
                    rest -= 1
                    i += 1
                while rest < 0:
                    big = max((b for b in base if base[b] > 1),
                              key=lambda b: base[b] - cap * pages[b] / total_pages)
                    base[big] -= 1
                    rest += 1
                want = base
                boxes = boxes_for(want)
            if not boxes or len(boxes) > sum(start_c.values()):
                # more boxes than free cells: no placement can hold them all,
                # so the caller widens the boxes instead of dropping any
                return None
            free_c = dict(start_c)
            out = defaultdict(list)
            per = defaultdict(list)
            for b in boxes:
                per[b['book']].append(b)
            merged = []                    # (progress through the book, box)
            for book, lst in per.items():
                n = len(lst)
                for i, box in enumerate(lst):
                    merged.append(((i + 0.5) / n, PUBLIC.index(book), i, box))
            # ---- the each-book schedule (order is sacred) ----------------
            # Every book's boxes get an ideal day, evenly spread over that
            # book's own line (window's first day → day before its MAZ day):
            # box i of n aims at `i·(line−1)/(n−1)`. The book is then walked
            # in reading order, so box i never lands before box i−1 — a page
            # read later is never printed on an earlier day (this is what
            # `verify_finals.py` did not catch: فارسی ص۵۲–۵۵ of ۳ آذر used to
            # come out *after* ص۴۸–۵۱ of ۲۲ آذر, i.e. the book read backwards).
            plan = []                      # (ideal day, deadline index, book, i, box, n)
            for book, lst in per.items():
                n = len(lst)
                line = line_of(lst[0]['dl'])
                for i, box in enumerate(lst):
                    ideal = line[0] if n == 1 else line[round(i * (len(line) - 1) / (n - 1))]
                    plan.append([ideal, i, book, box, n])
            # order the ideal days by **deadline first**: a book whose MAZ day
            # is near must not wait behind a book that has weeks left
            plan.sort(key=lambda t: (t[3]['dl'], t[0], PUBLIC.index(t[2]), t[1]))
            ideal_of = {(t[2], t[1]): t[0] for t in plan}
            # ---- assign every box a day: a small min-cost flow ------------
            # **revision 18, the placement.** Cutting the rows to boxes first and
            # then hoping a day-by-day greedy would seat them kept failing on
            # دی (۲۴ boxes, ۲۴ cells: one bad choice and the stage could not be
            # written). So the days are now assigned *globally*: every box of
            # every book is a unit of flow, every day a node with as many slots
            # as it has free cells, and the cheapest assignment wins —
            #
            #   * a ۷-hour day is cheaper than an ۸- or ۹-hour one (the light
            #     days must be used before the long ones),
            #   * a day near the box's own ideal day (`i·(line−1)/(n−1)` of
            #     its book's line) is cheaper, so the six books stay in step,
            #   * one book never takes two cells of the same day.
            #
            # Order is then free: a book's boxes are simply sorted onto the
            # days it was given, so page ۵۰ is never printed before page ۱۰.
            # No page and no box can be lost — the flow either seats every unit
            # or the stage is reported as impossible.
            out = defaultdict(list)
            free_h = {d['iso']: d['capacity'] for d in win}
            nxt = {b: 0 for b in per}

            # ---- tiny min-cost max-flow (successive shortest paths) --------
            class MCMF:
                def __init__(self):
                    self.g = []

                def node(self):
                    self.g.append([])
                    return len(self.g) - 1

                def edge(self, u, v, cap, cost):
                    self.g[u].append([v, cap, cost, len(self.g[v])])
                    self.g[v].append([u, 0, -cost, len(self.g[u]) - 1])

                def run(self, s, t):
                    total = 0
                    while True:
                        dist = [None] * len(self.g)
                        inq = [False] * len(self.g)
                        prev = [None] * len(self.g)
                        dist[s] = 0
                        q = [s]
                        while q:
                            u = q.pop(0)
                            inq[u] = False
                            for i, (v, cap, cost, _) in enumerate(self.g[u]):
                                if cap and (dist[v] is None or dist[u] + cost < dist[v]):
                                    dist[v] = dist[u] + cost
                                    prev[v] = (u, i)
                                    if not inq[v]:
                                        inq[v] = True
                                        q.append(v)
                        if dist[t] is None:
                            return total
                        # push one unit along the cheapest path
                        v, add = t, 10 ** 9
                        while v != s:
                            u, i = prev[v]
                            add = min(add, self.g[u][i][1])
                            v = u
                        v = t
                        while v != s:
                            u, i = prev[v]
                            self.g[u][i][1] -= add
                            self.g[v][self.g[u][i][3]][1] += add
                            v = u
                        total += add

            flow = MCMF()
            src, snk = flow.node(), flow.node()
            day_node = [flow.node() for _ in win]
            for j, d in enumerate(win):
                # the day's capacity is **hours**, not cells: a ۲-hour box on a
                # ۹-hour day would pass a cell check and still push the day to
                # ۱۱. Cells are already guaranteed by `capacity = 3·cells`, so
                # capping the sink by hours as well is the honest bound — and
                # it makes the ceiling a property of the solver, not of a
                # final assert.
                cap = min(max(0, start_c[d['iso']]),
                          max(0, d['capacity']))
                flow.edge(day_node[j], snk, cap, 0)
            # **interleave the six books through the window.** A box's place
            # in the queue is how far it sits inside its own book —
            # `(i+½)/n`, with the book's MAZ day as the tie-break — and rank r
            # of N takes the r-th day of the stage's window.
            #
            # The older scheme (cutting the rows book by book, then ranking by
            # deadline) put one book's boxes in a slab and left the window bare
            # behind it: مرحله ۱ had its ۶ boxes on ۳ days of a ۴۴-day window
            # (۱۰ days blank at the front, ۱۱ at the back) and مرحله ۵ likewise.
            # Interleaving puts every ۲۰٪ of the stage at every book's own ۲۰٪,
            # so the six books move together and the window is used edge to
            # edge — the student's «بقیهٔ بازه‌های جمع‌بندی» is this.
            # A book with only ۲ boxes (عربی ۵: ص۳۳–۶۴ = ۲ boxes) cannot be
            # spread by *rank* alone — its two boxes land on ranks ۳ and ۲۰ of
            # ۲۴ and both end up in the first half. So a book's target is the
            # **larger** of its rank and its own even progress, and every other
            # book is pulled towards it by the same rule. Only books with few
            # boxes are affected; with ۵–۱۰ boxes the two agree.
            ordered = sorted(
                (((i + 0.5) / len(lst), box['dl'], PUBLIC.index(book), i, book, box)
                 for book, lst in per.items() for i, box in enumerate(lst)))
            N = len(ordered)
            ideal_of = {}
            for r, (prog, _, _, i, book, box) in enumerate(ordered):
                t = round(r * (len(win) - 1) / (N - 1)) if N > 1 else len(win) // 2
                # a ۲-box book must straddle its block, not sit in one corner
                n_book = len(per[book])
                if n_book <= 2:
                    # its only hole must be about the even gap, at the even
                    # position too — a ۲-box book lands on ½ ± even/4
                    t = round((prog - 0.5 / n_book) / max(1e-9, 1 - 1 / n_book)
                              * (len(win) - 1)) if n_book > 1 else t
                elif n_book == 3:
                    t = max(t, round(prog * (len(win) - 1)))
                line = line_of(box['dl'])
                if line:
                    t = min(t, line[-1])          # never on/past its MAZ day
                ideal_of[(book, i)] = t

            # a (book, day) gate: at most **one box of a book a day**, so a
            # book is never read twice in a day (and never out of order)
            gates = {}
            for book, lst in per.items():
                for j in line_of(lst[0]['dl']):
                    g = flow.node()
                    flow.edge(g, day_node[j], 1, 0)
                    gates[(book, j)] = g

            slots = []                      # (book, i, ideal, box, unit node)
            for book, lst in per.items():
                n = len(lst)
                line = line_of(lst[0]['dl'])
                for i, box in enumerate(lst):
                    ideal = ideal_of[(book, i)]
                    u = flow.node()
                    flow.edge(src, u, 1, 0)
                    for j in line:
                        if start_c[win[j]['iso']] <= 0:
                            continue
                        # a ۷-hour day is preferred to an ۸- or ۹-hour one
                        # **spread first, then the ۷-hour preference — with a
                        # penalty big enough to actually win.**
                        #
                        # ۷-hour days are یکشنبه and سه‌شنبه (measured: ۷۲ of
                        # the year's ۲۳۴ days have a ۷-hour base). With a
                        # penalty of ۴۰ the flow happily walked past a free
                        # ۷-hour day to a ۹-hour one two days closer: the build
                        # put **۳۳ boxes on ۹-hour days while ۶۵ light days sat
                        # empty** — exactly the complaint «روزهایی ۷ ساعت هستند
                        # ولی هیچ باکسی ندارند». ۴۰۰ is the smallest penalty
                        # that makes the light day win whenever it is within
                        # reach (measured: ۹-hour boxes ۳۳ → ۶).
                        # ۶۰ به‌جای ۵۰: با پنجرهٔ کوتاه‌ترِ چتر نجات، جریمهٔ
                        # ۴۰۰ اجازهٔ انحراف تا ~۸ روز می‌داد که از سقف پخشِ
                        # هر کتاب (۱٫۵× فاصلهٔ یکنواخت + ۱) رد می‌شد؛ با ۶۰
                        # حداکثر انحراف ≤ ۶٫۶ روز می‌ماند و ترجیح روزهای ۷
                        # ساعته (۴۰۰ > ۶×۶۰) دست‌نخورده می‌ماند.
                        cost = abs(j - ideal) * 60 + (
                            0 if win[j]['base_hours'] <= 7 else 400)
                        flow.edge(u, gates[(book, j)], 1, cost)
                    slots.append((book, i, ideal, box, u))
            got = flow.run(src, snk)
            if got != len(slots):
                return None                 # the window cannot seat the boxes

            # read the assignment back: book → the days it was given. The unit
            # goes box → gate(book, day) → day; the gate that carries flow is
            # the one that was used (the gate's own edge to the day is full).
            gate_day = {g: j for (bk, j), g in gates.items()}
            days_of = defaultdict(list)
            for book, i, ideal, box, u in slots:
                for v, cap, cost, rev in flow.g[u]:
                    if v in gate_day and flow.g[v][rev][1] == 1:
                        days_of[book].append(gate_day[v])
                        break
            for book, lst in per.items():
                days = sorted(days_of[book])
                if len(days) != len(lst):
                    return None
                if len(set(days)) != len(days):
                    return None         # two boxes of a book in one day
                for k, j in enumerate(days):
                    box = lst[k]
                    iso = win[j]['iso']
                    free_h[iso] -= box['hrs']
                    free_c[iso] -= 1
                    nxt[book] += 1
                    out[iso].append((book, box['a'], box['b'], stage, box['hrs']))
            # ---- spread repair (post-flow) ------------------------------
            # The MCMF cost holds a book near its even-progress ideal, but
            # the 400 penalty on an 8-/9-hour day can push a box far enough
            # from its ideal to open a hole wider than the verifier ceiling
            # (1.5 x even spacing + 1). When that happens, walk the box at
            # the right edge of the widest hole into the free seat closest
            # to the middle of the same hole. The seat must still have a
            # free cell and free hours (free_c / free_h, already charged for
            # every box seated above) and the box stays strictly between its
            # reading-order neighbours — so capacity, one-box-a-day, the
            # 12-hour ceiling and page order all hold by construction. Every
            # accepted move strictly shrinks the widest hole, and a pass
            # with no legal move stops the loop.
            j_of = {d['iso']: j for j, d in enumerate(win)}
            for _pass in range(sum(len(v) for v in per.values()) + 1):
                worst = None                # (gap, book, a, b, i)
                for book, lst in per.items():
                    if len(lst) < 3:
                        continue            # a two-box line cannot have a hole
                    line = line_of(lst[0]['dl'])
                    pos = sorted(j_of[iso] for iso, ts in out.items()
                                 for t in ts if t[0] == book)
                    n = len(pos)
                    if n < 3:
                        continue
                    allowed = (len(line) - 1) / (n - 1) * 1.5 + 1
                    for i in range(n - 1):
                        a, b = pos[i], pos[i + 1]
                        gap = b - a
                        if gap > allowed and (worst is None or gap > worst[0]):
                            worst = (gap, book, a, b, i)
                if worst is None:
                    break
                gap, book, a, b, i = worst
                iso_b = win[b]['iso']
                tup = next(t for t in out[iso_b] if t[0] == book)
                hrs = tup[4]
                c = pos[i + 2] if i + 2 < len(pos) else None
                mid = (a + b) / 2
                best = None                 # (new_widest, j)
                for j in line_of(per[book][0]['dl']):
                    if not a < j < b:
                        continue
                    iso_j = win[j]['iso']
                    if any(t[0] == book for t in out[iso_j]):
                        continue            # one box of a book a day
                    if free_c[iso_j] < 1 or free_h[iso_j] < hrs:
                        continue            # no cell or no hours left there
                    new_widest = max(j - a, (c - j) if c is not None else 0)
                    if new_widest >= gap:
                        continue            # must strictly shrink the hole
                    if best is None or new_widest < best[0]:
                        best = (new_widest, j)
                if best is None:
                    break                   # structural hole: leave it be
                j = best[1]
                iso_j = win[j]['iso']
                out[iso_b].remove(tup)
                out[iso_j].append(tup)
                free_c[iso_b] += 1
                free_c[iso_j] -= 1
                free_h[iso_b] += hrs
                free_h[iso_j] -= hrs
            # keep the natural within-day order (book index, then pages)
            for iso in list(out):
                out[iso].sort(key=lambda t: (t[3], PUBLIC.index(t[0]), t[1]))

            if any(free_h[d['iso']] < 0 for d in win):
                return None                 # hours of a day were overbooked
            return out

        start_c = {d['iso']: d['cells'] for d in win}
        # one attempt: the rows are already cut to the cells their lines own
        placed = fits()
        if placed is None:
            raise AssertionError(f'stage {stage}: cannot place its rows '
                                 f'({total_pages} pages, {sum(start_c.values())} cells, {ndays} days)')
        for iso in placed:
            booked[iso].extend(placed[iso])

    # ---- 3) write the boxes onto their days -------------------------------
    for iso in sorted(booked):
        t, i = where[iso]
        d = weeks[t]['days'][i]
        for book, a, b, stage, hrs in booked[iso]:
            unit = dict(book=book, first=a, last=b, stage=stage, hours=hrs)
            d['boxes'].append(dict(kind='study', unit=unit,
                                   day=d['name'], date=d['date'], iso=iso))
    return ids, metas, weeks


def main():
    ids, metas, weeks = build()

    grid = {}                       # iso -> [unit placement records]
    for w in weeks:
        for d in w['days']:
            grid[d['iso']] = d['boxes']

    out_programs = []
    n_boxes = n_pages = n_hours = 0
    per_stage = Counter()
    for pid in ids:
        meta = json.loads(json.dumps(metas[pid]))
        added = 0
        for wi in range(len(meta['week_meta'])):
            for d in meta['days'][wi * 6:(wi + 1) * 6]:
                recs = grid.get(d['iso'], [])
                d['boxes'] = base_boxes(d)
                d['hours'] = sum(b.get('hours') or 0 for b in d['boxes'])
                for c in recs:
                    u = c['unit']
                    book = u['book']
                    # یک باکس = یک خواندنِ پیوسته؛ صفحهٔ جداکنندهٔ فصل وسطِ
                    # باکس نمی‌آید، پس `pages` همیشه دامنهٔ درس‌دار است
                    real = BI_units_in(book, u['first'], u['last'])
                    if not real:
                        continue          # nothing but front matter / a divider
                    pages = [real[0][0], real[-1][1]]
                    for k in range(u['first'], u['last'] + 1):
                        if page_kind(book, k) == 'non-lesson' and k not in (u['first'], u['last']):
                            pages = [real[0][0], real[-1][1]]
                            break
                    lo, hi = pages
                    d['boxes'].append(dict(
                        subject=TITLE,
                        topic=f'{book}؛ {segment(book, lo, hi)}',
                        detail='مطالعهٔ متن و تمرین کتاب',
                        stage=u['stage'],
                        hours=u['hours'], tests=0, pages=[lo, hi],
                        review=False, box_kind='study'))
                    d['hours'] += u['hours']
                    added += 1
                    n_hours += u['hours']
                    n_pages += hi - lo + 1
                    per_stage[u['stage']] += 1
        if not added:
            continue            # جامع سوم: پنجرهٔ نهایی تمام شده — باکسی ندارد
        meta['finals_layer'] = True
        out_programs.append(meta)
        n_boxes += added

    layer = {
        'meta': {'layer': 'finals',
                 'source': 'data/program.json',
                 'windows': {s: [STAGE_OPEN[s], BLOCK_CLOSE[s]]
                             for s in STAGE_ORDER},
                 'note': ('نیمهٔ اول کتاب‌ها از ۲۱ آذر، نیمهٔ دوم تا ۲۹ اسفند، '
                          'و کل کتاب یک بار دیگر از ۳۰ اسفند تا ۳۰ اردیبهشت؛ '
                          'مهر و خرداد در این لایه نیست.')},
        'programs': out_programs,
    }
    OUT.write_text(json.dumps(layer, ensure_ascii=False, indent=1),
                   encoding='utf-8')

    # ---- آمار — روی دادهٔ خروجیِ نهایی (روزهای واقعی برنامه) ---------------
    all_days = [d for p in out_programs for d in p['days']]
    filled_days = [d for d in all_days
                   if any(b.get('subject') == TITLE for b in d['boxes'])]
    per_day = Counter(sum(1 for b in d['boxes'] if b.get('subject') == TITLE)
                      for d in filled_days)
    over = [d['iso'] for d in all_days if d['hours'] > 12]
    print(f"برنامه‌های لایه: {len(out_programs)} | روزهای باکس‌دار: "
          f"{len(filled_days)} | باکس: {n_boxes} "
          f"(۴:{per_stage['۴']} ۵:{per_stage['۵']} ۸:{per_stage['۸']}) | "
          f"صفحه: {n_pages} | ساعت: {n_hours}")
    print("باکس در روز:", dict(sorted(per_day.items())))
    print("سقف ۱۲ ساعت:", "پاس" if not over else f"شکست {over}")
    print(f"خروجی: {OUT.relative_to(ROOT)}")


if __name__ == '__main__':
    main()
