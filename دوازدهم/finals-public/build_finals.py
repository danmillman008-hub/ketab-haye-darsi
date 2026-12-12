"""Finals layer (دروس نهایی) — a helper layer for the main grade-12 MAZ plan.

Revision 13 — the student's three orders
----------------------------------------
1. **No review boxes at all.** «باکس‌های مرور رو کلا حذف کن، من نیاز به مرور
   ندارم». The layer no longer writes a single «مرور …» box, and no «جمع‌بندی …»
   box either: MAZ's own جمع‌بندی phases are the student's reading, not a second
   pass we invent on top of them.
2. **Study boxes spread over both sheets of each two-week block**, never piled
   into week 1. Each stage's chunks get evenly spaced target slots over its
   whole window, so the boxes walk through week 1 and week 2 alike.
3. **Follow MAZ, don't improvise.** The only thing this layer adds is the page
   budget of the six public books, placed inside MAZ's own windows, each row
   before the day MAZ prints next to that subject.

What this file must get right (history in ISSUES.md)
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
# A row also has a **day budget**: «one finals box a day» is the rhythm of this
# layer (a 7 h day may take a second one). When a row's pages ÷ PAGES would ask
# for more boxes than its window has free days, the boxes get bigger instead of
# squeezing two onto the same day — the read is still one sitting, it just takes
# longer. This is what keeps ۱۸ روز of دی able to carry the ۱۹۳ pages MAZ asks
# for in that window.
MAX_BOXES_PER_DAY = 1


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
STAGE_ORDER = ['۱', '۳', '۴', '۵', '۸', '۹']
STAGE_EXAM = {s: e for s, e, *_ in STAGES}
# The day a stage's window opens: the day after the previous stage's exam.
# مرحله ۹ («آزمون‌های جامع شبیه‌ساز نهایی؛ یک روز قبل از امتحان نهایی هر درس —
# خرداد») is the only window that repeats the **whole** book: MAZ prints no page
# range for it, just the six books, because by then everything has been read.
# Its window opens the night after the last اردیبهشت exam (۲۹ اردیبهشت) and runs
# to the last day the calendar carries (۳ تیر).
STAGE_OPEN = {'۱': '1405-07-04', '۳': '1405-08-25', '۴': '1405-09-29',
              '۵': '1405-10-28', '۸': '1405-12-13', '۹': '1406-02-29'}
ROLLUP_STAGE = '۹'
ROLLUP_DEADLINE = '1406-04-03'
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


def build(_retry=None, grown_map=None):
    grown_map = grown_map or {}
    """Stage-window scheduler, revision 13.

    1. A row of MAZ's table owns the days of its window. MAZ prints one day
       next to every subject (دین ۱۹ آبان، زبان ۲۱، فارسی ۲۳، عربی ۲۵ …) and
       that day — not the stage's last exam day — is the deadline of that row.
    2. A row is cut into equal boxes (about PAGES pages each) and its boxes are
       laid along a straight line over the row's whole window: box i of n has
       day i·(days−1)/(n−1). A box is only ever placed **on its own day or
       later**, so the read spreads over both sheets of every fortnight instead
       of being eaten by the first week.
    3. One box a day. A 7 h day may take a second one only when the stage still
       has boxes left after every day carries one, and a stage that asks for
       more boxes than its window has days gets bigger boxes (a bigger box is
       still one sitting).
    4. Nothing is invented: there is no review box and no جمع‌بندی box in this
       layer. One box = one first read.
    """
    ids, metas = load()
    weeks = calendar(ids, metas)
    for w in weeks:
        for d in w['days']:
            d['capacity'] = 1 + d['spare']

    days_all = [(t, i, d) for t, w in enumerate(weeks) for i, d in enumerate(w['days'])]
    where = {d['iso']: (t, i) for t, i, d in days_all}

    # ---- 1) what each lane owes, and the day it owes it --------------------
    # **Every row is read in full, from its first page.** MAZ's rows overlap on
    # purpose: مرحله ۴ (دی) starts each book again at its first budgeted page
    # («در دی ماه باید همه درس‌ها از اول تا بودجه‌بندی خوانده شود») and مرحله ۸
    # repeats مرحله ۵'s pages. Deduping them — what revisions 11 and 12 did — is
    # exactly why دی looked like «a review of a few pages» instead of the whole
    # half-year read once, end to end.
    lanes = [dict(stage=st, book=book, a=a, b=b, deadline=dl)
             for st, dl, book, a, b in STAGES]

    # ---- 1b) مرحله ۹ — خرداد: the whole book, once, before the final exams ---
    # MAZ gives this stage no page budget: «آزمون‌های جامع شبیه‌ساز نهایی؛ یک روز
    # قبل از امتحان نهایی هر درس — خرداد». There is no new material left, so the
    # only honest reading of it is the six books again from page one to the last
    # lesson page. That is what the student asked for: «مثل دی ماه» — and like
    # دی it is a re-read, not a new chapter.
    for book in PUBLIC:
        lo, hi = BUDGET_SPAN[book]
        lanes.append(dict(stage=ROLLUP_STAGE, book=book, a=lo, b=hi,
                          deadline=ROLLUP_DEADLINE))

    booked = defaultdict(list)        # iso -> [(book, a, b, stage, deadline)]

    # ---- 2) cut each row into boxes and lay them on its own line ----------
    for stage in STAGE_ORDER:
        mine = [L for L in lanes if L['stage'] == stage]
        if not mine:
            continue
        close = max(L['deadline'] for L in mine)
        win = [(t, i, d) for t, i, d in days_all
               if STAGE_OPEN[stage] < d['iso'] <= close]
        if not win:
            raise AssertionError(f'stage {stage}: empty window')
        # one box a day is the rhythm, so the window's days are the box budget
        room = len(win)
        need = sum(max(1, ceil((L['b'] - L['a'] + 1) / PAGES)) for L in mine)
        # Box size has to satisfy two things at once: not more boxes than the
        # window has slots, and not more boxes in a row than that row has days
        # (one box a day is the rhythm, so a row of n boxes needs n days).
        grown = grown_map.get(stage, PAGES)
        for _ in range(60):
            # a row of n boxes needs n days of its own (one box a day), and the
            # window has only so many days in total
            caps = []
            for L in mine:
                have = sum(1 for t, i, d in win if d['iso'] < L['deadline'])
                caps.append(max(1, min(have, ceil((L['b'] - L['a'] + 1) / grown))))
            if sum(caps) <= room:
                break
            grown += 2
            if grown > 40:
                raise AssertionError(f'stage {stage}: window too small')

        need_second = need > len(win)     # only then may a day carry two
        plan = {}
        for L, cap_k in zip(mine, caps):
            k = cap_k
            lo, hi = L['a'], L['b']
            while lo < hi and lo in NON_LESSON.get(L['book'], {}):
                lo += 1
            while hi > lo and hi in NON_LESSON.get(L['book'], {}):
                hi -= 1
            parts = split_range(lo, hi, k)
            n = len(parts)
            plan[L['book']] = [
                dict(book=L['book'], a=ra, b=rb, stage=stage,
                     deadline=L['deadline'], j=j, n=n,
                     # its own line: from the window's first day to the last
                     # day it is allowed to use (the day before its MAZ day)
                     want=None)   # filled in below, once the slots are known
                for j, (ra, rb) in enumerate(parts)]

        # ---- spread the boxes over the window's slots ----------------------
        # The boxes are interleaved round-robin (one box of each book, then the
        # next box of each book) and box k of N is given the slot
        # k·(slots−1)/(N−1). That single rule does three things at once: every
        # book advances in step, the read is spread evenly from the window's
        # first day to its last (so both sheets of every fortnight are used),
        # and a book's boxes stay in reading order because they are handed out
        # at fixed steps of the same sequence.
        slots = [(w_i, k) for w_i, (t, i, d) in enumerate(win)
                 for k in range(d['capacity'])]
        order = []
        for j in range(max((len(v) for v in plan.values()), default=0)):
            for book in PUBLIC:
                if book in plan and j < len(plan[book]):
                    order.append(plan[book][j])
        if len(order) > len(slots):
            raise AssertionError(f'stage {stage}: {len(order)} boxes for '
                                 f'{len(slots)} slots')

        taken = [False] * len(slots)
        last = defaultdict(lambda: -1)
        N = len(order)
        for k, box in enumerate(order):
            mine_slots = [si for si, (w_i, _) in enumerate(slots)
                          if win[w_i][2]['iso'] < box['deadline']]
            legal = [si for si in mine_slots
                     if not taken[si] and si > last[box['book']]]
            if not legal:
                raise AssertionError(
                    f'stage {stage}: no slot for {box["book"]} {box["a"]}-{box["b"]}')
            # aim at the same fraction of **this book's own** usable slots, so
            # a book with an earlier MAZ day is not pushed to the window's end
            n = len(plan[box['book']])
            target = mine_slots[round(box['j'] * (len(mine_slots) - 1) / (n - 1))] \
                if n > 1 else mine_slots[0]
            placed = min(legal,
                         key=lambda si: (si < target, abs(si - target)))
            taken[placed] = True
            last[box['book']] = placed
            w_i, _ = slots[placed]
            d = win[w_i][2]
            booked[d['iso']].append((box['book'], box['a'], box['b'],
                                     box['stage'], box['deadline']))

    # ---- 3) write the boxes onto their days -------------------------------
    for iso in sorted(booked):
        t, i = where[iso]
        d = weeks[t]['days'][i]
        for book, a, b, stage, deadline in booked[iso]:
            unit = dict(book=book, first=a, last=b, stage=stage)
            d['boxes'].append(dict(kind='study', unit=unit,
                                   day=d['name'], date=d['date'], iso=iso))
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
                        hours=1, tests=0, pages=[lo, hi],
                        review=False, box_kind='study'))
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
