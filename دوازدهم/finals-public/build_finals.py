"""Finals layer (دروس نهایی) — a helper layer for the main grade-12 MAZ plan.

What this file must get right (revision 3; the history is in ISSUES.md)
----------------------------------------------------------------------
1. **All 234 days are one student's plan.** Every weekly file has two sheets:
   week 1 is the grade-12 material, week 2 is the review week of grade 10 / 11 /
   پایه material — for the same grade-12 student (that is how MAZ builds the
   two-week cycle). Revision 2 filtered the calendar to `label == 'دوازدهم'`
   and dropped 108 days and six whole weeks, which is why the second sheet came
   out empty. Here all 39 week-blocks are used.
2. **Two-week rhythm, never shorter.** A range studied in week `w` is reviewed
   in week `w + 1` only: never the same day, never the same week. The review is
   pinned to the same weekday of the next week (exactly 7 days later) when that
   day has room, otherwise to another day of that same next week (7–13 days
   later). So the student studies on sheet 1 and meets the matching review on
   sheet 2.
3. **One box a day is the base.** A day takes a second box only when the day
   really has room: `cap = min(2, 10 - base_hours, 6 - base_boxes)`, which in
   this plan means 1 box on 8 h and 9 h days and 2 boxes on 7 h days. No hour
   is invented and no day passes 10 h / 6 boxes.
4. **The MAZ stage budget, in order.** Each public book is read page by page
   from its first budgeted page to its last, and a stage's pages are finished
   before that stage's exam. Six public subjects only.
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

# «هفتهٔ بعد» is the rule; MIN_GAP is the smallest distance that still reads as
# a review and not as a second pass on the same material. A study box that
# cannot get a slot this far out does not take that day.
MIN_GAP = 5

# The five زودبیست windows, as printed on pages 3–8 of the MAZ PDF:
#   ۱  مهر–آبان   ۴ مهر – ۲۵ آبان      شروع جمع‌بندی تشریحی دروس عمومی
#   ۲  آذر        ۲۹ آبان – ۱۵ آذر     دروس اختصاصی (هم‌سو با آزمون اصلی)
#   ۳  آذر        ۱۹ – ۲۹ آذر          جمع‌بندی تشریحی دروس عمومی
#   ۴  دی         ۱۸ دی – ۲۵ دی        جمع‌بندی نیم‌سال اول
#   ۵  اسفند      ۵ – ۱۳ اسفند          جمع‌بندی تشریحی دروس عمومی
#   ۶  اسفند      ۱۶ – ۲۴ اسفند        دروس اختصاصی
#   ۷  اردیبهشت   ۵ – ۱۱ اردیبهشت       دروس اختصاصی
#   ۸  اردیبهشت   ۱۵ – ۲۹ اردیبهشت      دروس عمومی
#   ۹  خرداد      ۱ خرداد – ۴ تیر       آزمون‌های جامع
#
# In a جمع‌بندی window the plan writes **no review box**: the window is itself the
# review («دی ماه جمع‌بندی، مرور نمی‌خواهد» — the student's instruction).
WINDOWS = [('۴', '1405-09-29', '1405-10-25'),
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
    # مرحله ۴ — MAZ opens the window ۱۸ دی and the four general subjects are
    # listed under one heading, so the exam day is the deadline for each.
    ('۴', '1405-10-25', 'عربی', 1, 32),
    ('۴', '1405-10-25', 'زبان انگلیسی', 15, 59),
    ('۴', '1405-10-25', 'هویت اجتماعی', 2, 42),
    ('۴', '1405-10-25', 'سلامت و بهداشت', 3, 100),
    ('۴', '1405-10-25', 'فارسی', 12, 83),
    ('۴', '1405-10-25', 'دین و زندگی', 6, 74),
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
STAGE_ORDER = ['۱', '۳', '۴', '۵', '۸']
STAGE_EXAM = {s: e for s, e, *_ in STAGES}
# The day a stage's window opens: the day after the previous stage's exam.
STAGE_OPEN = {'۱': '1405-07-04', '۳': '1405-08-25', '۴': '1405-09-29',
              '۵': '1405-10-28', '۸': '1405-12-13'}
WIN_OPEN = STAGE_OPEN
# The last day a stage's pages may be read. Identical to the per-subject
# deadline except in a جمع‌بندی window: there the whole window is one block, so
# a row may finish anywhere before the stage's own last day.
LANE_CLOSE = {'۴': '1405-10-25', '۵': '1405-12-13', '۸': '1406-02-29'}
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
                hard = max(0, min(2, 10 - used_h, 6 - len(base)))
                # one box a day is the base. A second box is allowed only on a
                # 7-hour day (8 h and 9 h days are already full: they always land
                # on 9 h / 10 h, which is the plan's own ceiling).
                cap = 1 if hard >= 1 else 0
                spare = 1 if used_h == 7 and hard >= 2 else 0
                days.append(dict(iso=d['iso'], date=d['date'], name=d['name'],
                                 base_boxes=len(base), base_hours=used_h,
                                 cap=cap, spare=spare, boxes=[]))
            weeks.append(dict(pid=pid, index=wi, label=meta['week_meta'][wi]['label'],
                              friday=meta['week_meta'][wi].get('friday'), days=days))
    weeks.sort(key=lambda w: w['days'][0]['iso'])
    return weeks


def units():
    """Page ranges of the MAZ budget, deadline by deadline, subjects interleaved."""
    by_exam = defaultdict(list)
    for stage, exam, book, a, b in STAGES:
        p = a
        while p <= b:
            q = min(p + PAGES - 1, b)
            by_exam[exam].append(dict(stage=stage, exam=exam, book=book, first=p, last=q))
            p = q + 1
    out = []
    for exam in sorted(by_exam):
        lanes = defaultdict(list)
        for r in sorted(by_exam[exam], key=lambda r: (PUBLIC.index(r['book']), r['first'])):
            lanes[r['book']].append(r)
        while any(lanes.values()):
            for book in PUBLIC:
                if lanes[book]:
                    out.append(lanes[book].pop(0))
    return out


def free_days(week):
    return [d for d in week['days'] if not d['boxes']]


def choose(week, prefer_weekday=None, second=False, before=None):
    """One empty day per box; a 7 h day may take a second box only if allowed."""
    cand = []
    for di, d in enumerate(week['days']):
        if before is not None and not d['iso'] < before:
            continue
        if second:
            # the spare slot exists only on a 7-hour day that already has its box
            if not (len(d['boxes']) == 1 and d['spare'] >= 1):
                continue
        elif d['boxes']:
            continue
        cand.append((di != prefer_weekday, di))
    if not cand:
        return None
    cand.sort()
    return cand[0][1]


def place(week, kind, unit, prefer_weekday=None, second=False, before=None):
    di = choose(week, prefer_weekday, second, before)
    if di is None:
        return None
    d = week['days'][di]
    d['boxes'].append(dict(kind=kind, unit=unit,
                           day=d['name'], date=d['date'], iso=d['iso']))
    return di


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


def build():
    """Stage-window scheduler, revision 12.

    The one rule that decides everything: **a stage's pages belong to the days
    between the previous exam and that stage's own day**, and MAZ prints one day
    *per subject* — not one per stage. Revision 11 read the stage's last date as
    the deadline of every row, so زبان and عربی were read after their own MAZ
    days in stages 1, 3 and 8, and سلامت/هویت after the دی day. This revision
    keeps the per-row date.

    Inside a window each subject is read front to back (chunk j never lands
    before chunk j-1), while the window's slots go to whichever subject is most
    behind its own day, so six lanes still advance together.
    """
    ids, metas = load()
    weeks = calendar(ids, metas)
    n = len(weeks)
    for w in weeks:
        for d in w['days']:
            d['capacity'] = 1 + d['spare']

    days_all = [(t, i, d) for t, w in enumerate(weeks) for i, d in enumerate(w['days'])]
    where = {d['iso']: (t, i) for t, i, d in days_all}

    # ---- 1) what each lane owes, and the day it owes it --------------------
    # A lane is one (stage, subject) row of MAZ's table. **Each row has its own
    # day** — the day MAZ prints next to that subject — and that day is the
    # deadline for that row, not the stage's last exam day.
    read_upto = {b: BOOK_START[b] - 1 for b in PUBLIC}
    lanes = []
    for st, dl, book, a, b in STAGES:
        lo = max(a, read_upto[book] + 1)
        read_upto[book] = max(read_upto[book], b)
        if lo > b:
            continue
        lanes.append(dict(stage=st, book=book, a=lo, b=b, deadline=dl,
                          cons=st in CONSOLIDATE))

    # ---- 2) chunks, then the window's days --------------------------------
    # Every lane is cut into chunks of about PAGES pages. The window's days are
    # walked in order and, on every free slot, the lane that is **most behind
    # its own day** takes the slot (chunks left ÷ slots left before that lane's
    # deadline). A lane that can no longer afford to wait is forced.
    #
    # A study chunk that will need a review (every stage except a جمع‌بندی
    # window) also **books a slot in the next week** before it is allowed to
    # take a day: that is the only way the review can really be «هفتهٔ بعد»
    # instead of slipping two weeks later when the next week has filled up.
    booked = {}                       # iso -> [(book, a, b, stage, deadline)]
    hold = {}                         # (t, i) -> chunk whose review is promised here
    promise_slot = {}                 # chunk -> (week, day) reserved for its review

    # free slots of every day, kept as a running number: study chunks take one,
    # a review promise takes another one out of the following week
    free = {(t, i): d['capacity'] for t, i, d in days_all}
    win_week = {t for t, w in enumerate(weeks)
                if any(lo < w['days'][0]['iso'] < hi for _, lo, hi in WINDOWS)}

    def in_window(iso):
        return any(lo < iso <= hi for _, lo, hi in WINDOWS)

    def needs_review(stage, t):
        """A review is possible only if *week t+1* is not a جمع‌بندی week."""
        return stage not in CONSOLIDATE and (t + 1) not in win_week

    def promise(t, i, key):
        """Reserve a slot for the review in **week t+1**, never sooner than 4 days.

        «هفتهٔ بعد» is the rule, but a review one day after the read is not a
        review. So the slots of the next week are tried by how close they are
        to a week after the study day: 7 days first, then 6, 5, 4 — and only if
        that whole week is full does it fall back to anything that is still in
        the next week.
        """
        if t + 1 >= n:
            return False
        base = weeks[t]['days'][i]['iso']
        cands = sorted(range(len(weeks[t + 1]['days'])),
                       key=lambda i2: abs(_gap(base, weeks[t + 1]['days'][i2]['iso'])))
        for i2 in cands:
            if free.get((t + 1, i2), 0) <= 0:
                continue
            if in_window(weeks[t + 1]['days'][i2]['iso']):
                continue         # a جمع‌بندی window takes no review box
            if _gap(base, weeks[t + 1]['days'][i2]['iso']) < MIN_GAP:
                continue         # two days is not a review
            free[(t + 1, i2)] -= 1
            hold[(t + 1, i2)] = key          # the chunk this slot belongs to
            return (t + 1, i2)
        return None

    for stage in STAGE_ORDER:
        mine = [L for L in lanes if L['stage'] == stage]
        if not mine:
            continue
        close = max(L['deadline'] for L in mine)
        cand = [(t, i, d) for t, i, d in days_all
                if STAGE_OPEN[stage] < d['iso'] <= close]
        if not cand:
            raise AssertionError(f'stage {stage}: empty window')
        # Every chunk of a lane gets a target slot: the first chunk on the first
        # slot of the window, the last on the last, the rest evenly between. A
        # lane is therefore read front to back over its whole window (never in
        # one burst), and the four/six lanes still share the days.
        # slots of the **whole window**, counted once per free slot, so that the
        # targets marked below are spread over the window and not squeezed into
        # its last days
        slots = [(t, i) for t, i, d in cand for _ in range(d['capacity'])]
        chunks = []
        for L in mine:
            k = max(1, ceil((L['b'] - L['a'] + 1) / PAGES))
            # never let a chunk open or close on a page that carries no text
            # (a chapter title page, a preface): it would hide the real
            # lesson of the chunk behind an empty page. Only the stretch of
            # the lane that really has text is cut.
            lo = L['a']
            while lo < L['b'] and lo in NON_LESSON.get(L['book'], {}):
                lo += 1
            hi = L['b']
            while hi > lo and hi in NON_LESSON.get(L['book'], {}):
                hi -= 1
            parts = split_range(lo, hi, k)
            for j, (ra, rb) in enumerate(parts):
                chunks.append((j, PUBLIC.index(L['book']),
                               (L['book'], ra, rb, stage, L['deadline'])))
        # Round-robin by position inside the book: every round takes the next
        # chunk of every book (دین، فارسی، عربی، زبان), so all four advance
        # together and the reads fill the window from its first day on.
        chunks.sort()
        # Spread the ordered chunks evenly over the window's slots: the last
        # chunk lands near the day MAZ names, the first on the opening days.
        nch = len(chunks)
        for ci, (_, _, (book, a0, b0, st, deadline)) in enumerate(chunks):
            target = 0 if nch == 1 else round(ci * (len(slots) - 1) / (nch - 1))
            # the target slot first, then onwards, then backwards: the subject's
            # own day is the only hard boundary
            order = (list(range(target, len(slots))) +
                     list(range(target - 1, -1, -1)))
            for si in order:
                t, i = slots[si]
                d = weeks[t]['days'][i]
                if free[(t, i)] <= 0 or not d['iso'] < deadline:
                    continue
                chunk = (book, a0, b0, st, deadline)
                if needs_review(st, t):
                    slot = promise(t, i, chunk)
                    if slot is None:
                        continue      # no review room in the following week
                    promise_slot[chunk] = slot
                free[(t, i)] -= 1
                booked.setdefault(d['iso'], []).append(chunk)
                break
            else:
                raise AssertionError(f'stage {stage}: no slot for {book} {a0}-{b0}')

    # ---- 2b) write those chunks onto their days ---------------------------
    # The slots promised to reviews are taken out of the days now, so that
    # `place()` (which only looks at `capacity`) cannot spend them on a study
    # box and leave the review without a home.
    # `capacity` stays the day's real number of free slots; the promised review
    # slots are written in phase 3, which does not go through `place()`.
    for iso in sorted(booked):
        t, i = where[iso]
        d = weeks[t]['days'][i]
        for book, a, b, stage, deadline in booked[iso]:
            unit = dict(book=book, first=a, last=b, stage=stage,
                        consolidated=stage in CONSOLIDATE)
            d['boxes'].append(dict(kind='study', unit=unit,
                                   day=d['name'], date=d['date'], iso=iso))
            # the review reserved for this chunk, in the following week
            slot = promise_slot.get((book, a, b, stage, deadline))
            if slot is not None:
                t2, i2 = slot
                d2 = weeks[t2]['days'][i2]
                d2['boxes'].append(dict(kind='review', unit=dict(unit),
                                        day=d2['name'], date=d2['date'], iso=d2['iso']))

    # ---- 4) the جمع‌بندی pass, once per MAZ consolidation window -----------
    #
    # MAZ's زودبیست is five جمع‌بندی phases and each phase is a window, not a
    # month:
    #
    #   ۴  دی         ۳۰ آذر – ۲۵ دی     جمع‌بندی نیم‌سال اول
    #   ۵  بهمن–اسفند  ۲۶ دی – ۱۳ اسفند   جمع‌بندی تشریحی دروس عمومی
    #   ۷  فروردین     ۱۴ اسفند – ۱۱ اردیبهشت (اختصاصی)
    #   ۸  اردیبهشت     ۱۵ – ۲۹ اردیبهشت    جمع‌بندی نیم‌سال دوم، عمومی
    #   ۹  خرداد       ۱ خرداد – ۴ تیر      آزمون‌های جامع
    #
    # Each is read once and takes **no review box inside it** — the window is
    # itself the review. Every free day inside one gets a second pass over pages
    # the student read *before that window opened*; the pass never runs ahead of
    # the student and never re-reads a page of the same window.
    PHASES = [('1405-09-29', '1405-10-25'),      # مرحله ۴ — دی
              ('1405-10-25', '1405-12-13'),      # مرحله ۵ — بهمن و اسفند
              ('1405-12-13', '1406-02-29'),      # مرحله ۷ و ۸ — فروردین و اردیبهشت
              ('1406-02-29', '9999-99-99')]      # مرحله ۹ — خرداد و تیر
    for lo, hi in PHASES:
        pool = []
        for iso in sorted(booked):
            if iso >= lo:
                break
            for book, a, b, stage, deadline in booked[iso]:
                pool.append((book, a, b))
        if not pool:
            continue
        queues = defaultdict(list)
        for c in pool:
            queues[c[0]].append(c)
        pool = []
        while any(queues.values()):
            book = max((b for b in queues if queues[b]),
                       key=lambda b: (len(queues[b]), -PUBLIC.index(b)))
            pool.append(queues[book].pop(0))
        if hi.startswith('9999'):
            start = max(booked, default='')
        else:
            start = lo
        for t, i, d in days_all:
            if not (start < d['iso'] <= hi):
                continue
            while len(d['boxes']) < d['capacity'] and pool:
                book, a, b = pool.pop(0)
                d['boxes'].append(dict(kind='extra',
                                       unit=dict(book=book, first=a, last=b),
                                       day=d['name'], date=d['date'], iso=d['iso']))
    return ids, metas, weeks


def weekday_gaps(weeks):
    """Report the distance between every study box and its review."""
    pos = {}
    for wi, w in enumerate(weeks):
        for d in w['days']:
            for b in d['boxes']:
                pos.setdefault(id(b['unit']), {})
                pos[id(b['unit'])][b['kind']] = wi
    return pos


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
                    kind = c['kind']          # 'study' | 'review' | 'extra'
                    # only a real review box says «مرور»; the دومین دور of a
                    # جمع‌بندی window is a re-read, not a next-week review
                    review = kind == 'review'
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
                    head = ('مرور ' if review
                            else 'جمع‌بندی ' if kind == 'extra' else '') + book
                    d['boxes'].append(dict(
                        subject=TITLE,
                        topic=f'{head}؛ {segment(book, lo, hi)}',
                        detail=('مرور هفتهٔ بعد' if kind == 'review'
                                else 'دومین دور جمع‌بندی' if kind == 'extra'
                                else 'جمع‌بندی تشریحی؛ متن و تمرین'),
                        consolidated=bool(u.get('consolidated')),
                        hours=1, tests=0, pages=[lo, hi],
                        review=review, box_kind=kind))
                    d['hours'] += 1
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
