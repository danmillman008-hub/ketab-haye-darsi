"""Finals layer (دروس نهایی) — a helper layer for the main grade-12 MAZ plan.

Revision 16 — the whole brochure read, and the ۱۰-hour ceiling gone
-------------------------------------------------------------------
The student's two orders:
1. **«سقف ده ساعت را بشکن»** — a day may now reach ۱۲ hours (`DAY_CEILING`), so
   a 9-hour day has three free hours for finals reading instead of one.
2. **«مجبورت می‌کنم تا پی‌دی‌اف رو کامل بررسی نکردی هیچ کاری انجام ندی»** — the
   whole 8-page brochure is read before any schedule change. That reading is
   `MAZ_SOURCE.md`, and `maz_source.py --check` diffs it row by row with
   `STAGES` below.

What revisions 13–15 got wrong and this one fixes:
* **مرحله ۴ (دی) has no تاریخ column** (page 5 prints a single «دروس» column).
  The deadline is the header's own sentence, «از تاریخ ۱ تا ۱۸ دی‌ماه» — ۱۸ دی,
  not ۲۵ دی (which was the نوبت اول exam day).
* **A box's hours are its pages.** Revision 15 printed «۱ ساعت» under a
  ۲۷-page box. That is the «۲۶ صفحه در یک باکس» complaint. Now
  `hours = round(pages / PAGES)`, capped at `HOURS_PER_CELL = 3`, and a stage
  whose window has fewer free cells than one-hour boxes gets wider boxes that
  say how wide they are.
* **A book never goes backwards.** Boxes of one book are placed in window order,
  each on its own day or later, so صفحه ۱۳ is always read before صفحه ۱۴.

The layer still writes **no review box and no جمع‌بندی box**: one box = one read.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from math import ceil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'دوازدهم/annual/data'
OUT = ROOT / 'دوازدهم/finals-public/data'

FA = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')
TITLE = 'دروس نهایی'
PAGES = 7                 # printed pages in one study box (≈7 pages an hour)
MAX_BOX = 16              # a box bigger than this is not one sitting any more
# A box may be cut narrower than the nominal ۷ صفحه when a stage's window has
# far more free cells than its pages need: «با کس بزرگ نماند». A ۴–۵-page box
# is still one sitting (۱ ساعت) and it lets the ۷-hour days carry a box too.
BOX_MIN_PAGES = 3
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
PAGES_PER_HOUR = 7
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
STAGE_ORDER = ['۱', '۳', '۴', '۵', '۸', '۹']
STAGE_EXAM = {s: e for s, e, *_ in STAGES}
# The day a stage's window opens: the day after the previous stage's exam.
# مرحله ۹ («آزمون‌های جامع شبیه‌ساز نهایی؛ یک روز قبل از امتحان نهایی هر درس —
# خرداد») is the only window that repeats the **whole** book: MAZ prints no page
# range for it, just the six books, because by then everything has been read.
# Its window opens the night after the last اردیبهشت exam (۲۹ اردیبهشت) and runs
# to the last day the calendar carries (۳ تیر).
STAGE_OPEN = {'۱': '1405-07-04', '۳': '1405-08-25', '۴': '1405-09-29',
              '۵': '1405-10-18', '۸': '1405-12-13', '۹': '1406-02-29'}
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
    ids = sorted(p.stem for p in SRC.glob('*.json') if not p.stem.startswith('premium'))
    ids = [i for i in ids if not i.startswith('premium')]
    metas = {pid: json.loads((SRC / f'{pid}.json').read_text()) for pid in ids}
    return ids, metas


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
    # ---- 1b) مرحله ۹ — خرداد: the whole book again, before its final exam ---
    # MAZ gives this stage no page budget («آزمون‌های جامع شبیه‌ساز نهایی؛ یک روز
    # قبل از امتحان نهایی هر درس — خرداد»), so the only honest reading of it is
    # the six books again from page one to the last lesson page.
    for book in PUBLIC:
        lo, hi = BUDGET_SPAN[book]
        rows[ROLLUP_STAGE][book].append((lo, hi, ROLLUP_DEADLINE))

    booked = defaultdict(list)        # iso -> [(book, a, b, stage, hours)]
    for stage in STAGE_ORDER:
        if stage not in rows:
            continue
        mine = [(b, r) for b, rs in rows[stage].items() for r in rs]
        close = max(r[2] for _, r in mine)
        win = [d for t, i, d in days_all if STAGE_OPEN[stage] < d['iso'] <= close]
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

        def boxes_for(size):
            """Cut every row into boxes of `size` pages (never fewer than 1)."""
            out = []
            for book, rs in rows[stage].items():
                total = sum(b - a + 1 for (a, b, _) in rs)
                line = line_of(rs[0][2])
                # a book may not take more boxes than its line has cells: two
                # cells a day at most, and the other books need cells too
                # one box per free cell at most, and never a box of fewer
                # than BOX_MIN_PAGES pages when the row can carry it (`۵ صفحه =
                # ۱ ساعت`); a ۲-page box is a waste of a cell the sheet does
                # not have
                n = max(1, min(len(line) * PER_CELL, len(line) + 1,
                               ceil(total / size)))
                for (ra, rb) in split_range(rs[0][0], rs[-1][1], n):
                    pg = rb - ra + 1
                    out.append(dict(book=book, a=ra, b=rb, dl=rs[0][2],
                                    hrs=max(1, min(HOURS_PER_CELL,
                                                   round(pg / PAGES)))))
            out.sort(key=lambda x: (x['dl'], PUBLIC.index(x['book']), x['a']))
            return out

        def fits(size):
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
            boxes = boxes_for(size)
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
            # ---- each book on its own line, in reading order -------------
            # One book at a time, in the order of its MAZ day, and inside the
            # book box by box (so a page read later never lands on an earlier
            # day — the bug that had فارسی read backwards). Box i of n aims at
            # `i·(line−1)/(n−1)` of **its own line**, i.e. the window's first
            # day to the day before the book's MAZ day: the whole window fills,
            # week by week, because the six lines all span the same window.
            # When the aimed day is taken, the box takes the nearest free day
            # *after* the previous box of its book; a ۷-hour day wins a tie.
            out = defaultdict(list)
            free_h = {d['iso']: d['capacity'] for d in win}
            order_books = sorted(per, key=lambda b: (per[b][0]['dl'], PUBLIC.index(b)))
            for book in order_books:
                lst = per[book]
                n = len(lst)
                line = line_of(lst[0]['dl'])
                if not line or n > len(line) * PER_CELL:
                    return None
                last = -1
                for i, box in enumerate(lst):
                    slot = line[0] if n == 1 else line[round(i * (len(line) - 1) / (n - 1))]
                    # a day takes the box only if it has a free cell **and** the
                    # hours left under the ۱۲-hour ceiling. The step must also
                    # leave one free day per remaining box of this book, or the
                    # book's own boxes would queue up behind each other at the
                    # window's end.
                    left = [j for j in line if j > last]
                    free = [j for j in left if free_c[win[j]['iso']] > 0
                            and free_h[win[j]['iso']] >= box['hrs']]
                    if not free:
                        return None
                    need = n - i - 1
                    capped = [j for j in free
                              if len([x for x in free if x >= j]) >= need + 1]
                    if capped:
                        free = capped
                    # never after the book's own MAZ day (the line stops there)
                    near = [j for j in free if abs(j - slot) <= max(2, len(line) // 6)]
                    pool = near or free
                    j = min(pool, key=lambda j: (abs(j - slot)
                                                 + 1.0 * (win[j]['base_hours'] - 7),
                                                 abs(j - slot),
                                                 -free_c[win[j]['iso']]))
                    iso = win[j]['iso']
                    free_c[iso] -= 1
                    free_h[iso] -= box['hrs']
                    last = j
                    out[iso].append((book, box['a'], box['b'], stage, box['hrs']))
            return out

            return out

        start_c = {d['iso']: d['cells'] for d in win}
        placed = None
        # a box is one sitting: start at ۷ صفحه = ۱ ساعت and widen only as far
        # as the stage's own free cells force (never past ۳ ساعت)
        for size in range(BOX_MIN_PAGES, HOURS_PER_CELL * PAGES + 1):
            placed = fits(size)
            if placed is not None:
                break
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
    OUT.mkdir(parents=True, exist_ok=True)
    ids, metas, weeks = build()

    grid = {}                       # iso -> [box dict]
    for w in weeks:
        for d in w['days']:
            grid[d['iso']] = d['boxes']

    for pid in ids:
        meta = json.loads(json.dumps(metas[pid]))
        for wi, wk in enumerate(meta['week_meta']):
            for d in meta['days'][wi * 6:(wi + 1) * 6]:
                boxes = grid.get(d['iso'], [])
                if not boxes:
                    # keep the approved day exactly as it is (only the generic
                    # old finals box is dropped: it is obsolete)
                    d['boxes'] = base_boxes(d)
                    d['hours'] = sum(b.get('hours') or 0 for b in d['boxes'])
                    continue
                d['boxes'] = base_boxes(d)
                d['hours'] = sum(b.get('hours') or 0 for b in d['boxes'])
                for c in boxes:
                    u = c['unit']
                    # revision 13: every box of this layer is one first read.
                    # No «مرور …» box and no «جمع‌بندی …» box is written.
                    kind = 'study'
                    review = False
                    book = u['book']
                    # a span that runs over a chapter-divider page is clamped to
                    # the lesson pages it really contains, so that `pages` and the
                    # printed «درس …؛ صa–b» always say the same thing
                    real = BI_units_in(book, u['first'], u['last'])
                    if not real:
                        continue          # nothing but front matter / a divider
                    lo, hi = u['first'], u['last']   # the budget's own span …
                    pages = [real[0][0], real[-1][1]]   # … always the lesson pages
                    for k in range(u['first'], u['last'] + 1):
                        # … trimmed to the lesson pages, but never across a page
                        # that belongs to no lesson (a chapter divider): a box is
                        # one unbroken read, so ص92–101 keeps ص101 and says so
                        if page_kind(book, k) == 'non-lesson' and k not in (u['first'], u['last']):
                            pages = [real[0][0], real[-1][1]]
                            break
                    lo, hi = pages
                    head = book
                    d['boxes'].append(dict(
                        subject=TITLE,
                        topic=f'{head}؛ {segment(book, lo, hi)}',
                        detail='مطالعهٔ متن و تمرین کتاب',
                        stage=u['stage'],
                        hours=u['hours'], tests=0, pages=[lo, hi],
                        review=False, box_kind='study'))
                    d['hours'] += u['hours']
        meta['id'] = pid + '-finals'
        meta['title'] = meta['title'] + ' — با دروس نهایی'
        meta['directory'] = 'دوازدهم/finals-public/' + meta['directory'].split('/', 1)[1]
        meta['stem'] = meta['stem'] + ' — با دروس نهایی'
        meta['finals_layer'] = True
        (OUT / f'{pid}.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1))

    allb = [b for v in grid.values() for b in v]
    study = [b for b in allb if b['kind'] == 'study']
    rev = [b for b in allb if b['kind'] == 'review']
    gaps = [b['box_day'] for b in []]
    n_extra = sum(1 for v in grid.values() for b in v if b['kind'] == 'extra')
    print('weeks', len(weeks), '| days', len(grid),
          '| boxes', len(allb), '| study', len(study), '| review', len(rev),
          '| extra (Khordad)', n_extra,
          '| pages', sum(b['unit']['last'] - b['unit']['first'] + 1
                          for b in allb if b['kind'] == 'study'),
          '| hours', len(allb),
          '| max boxes/day', max(len(v) for v in grid.values()))
    per = Counter(len(v) for v in grid.values())
    print('boxes per day', dict(sorted(per.items())))
    print('subjects', dict(Counter(b['unit']['book'] for b in study)))


if __name__ == '__main__':
    main()
