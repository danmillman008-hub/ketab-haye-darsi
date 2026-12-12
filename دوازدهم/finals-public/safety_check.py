"""Safety check of the **published** finals layer against MAZ itself.

Why another checker
-------------------
`verify_finals.py` checks the plan against `build_finals.py`'s own tables, and
`audit_against_books.py` checks it against the six textbooks. Neither answers the
three questions the student asked in one place:

1. **«باکسی جا نیفتاده و باگ جدیدی ساخته نشده؟»** — are all boxes really in the
   calendar, exactly once, with no duplicate and no orphan?
2. **«صفحاتی جا نمونده باشه؟»** — is every page of every MAZ row covered, with no
   gap and no overlap inside the stage?
3. **«منطبق با برنامهٔ ماز هست؟»** — does each (stage, subject) block cover
   *exactly* the page span that MAZ prints for it, on a date before MAZ's own day?

So this file reads MAZ **again, from the PDF**, and the program **again, from the
published JSON**, and compares the two without importing `build_finals.py` at
all. It is deliberately redundant: a bug would have to be repeated in three
different readings to pass.

    .venv/bin/python دوازدهم/finals-public/safety_check.py        # report
    .venv/bin/python دوازدهم/finals-public/safety_check.py --strict  # exit 1 on warning
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import book_index as BI          # the books, read from the PDFs
import maz_source as MAZ         # the budget, read from MAZ's PDF

DATA = BASE / 'data'
TITLE = 'دروس نهایی'
FA = str.maketrans('۰۱۲۳۴۵۶۷۸۹', '0123456789')
PAGES_PER_HOUR = 15
STAGE_ORDER = ['۱', '۳', '۴', '۵', '۸', '۹']
# **revision 21 — the student's five blocks, which outrank MAZ's dates.**
#
#   ۱  ۴ مهر → ۳۰ آذر          MAZ stages ۱ and ۳ exactly as printed
#   ۴  ۱ دی → ۳۰ دی            the FIRST HALF of every book — all six together
#   ۵  ۱ بهمن → ۲۹ اسفند       the SECOND HALF of every book — all six together
#   ۸  ۱ فروردین → ۳۱ اردیبهشت  the WHOLE book again
#   ۹  ۱ خرداد → ۳۱ خرداد       the WHOLE book again — خرداد is a second دی
#
# The windows are the student's («اینو حالا چه مطابق باشه با برنامه ماز چه نباشه
# باید اینجور بنویسی»). What is kept from MAZ is the **content**: where each
# book's first half ends, and the order of pages inside it. Only stages ۱ and ۳
# are still measured against MAZ's own printed days.
WINDOW_OPEN = {'۱': '1405-07-04', '۳': '1405-08-25',
               '۴': '1405-09-29', '۵': '1405-10-30',
               '۸': '1405-12-29', '۹': '1406-02-29'}
WINDOW_CLOSE = {'۱': '1405-08-25', '۳': '1405-09-29',
                '۴': '1405-10-30', '۵': '1405-12-29',
                '۸': '1406-02-29', '۹': '1406-04-03'}
# The day each block must be finished by — not a MAZ row date:
#   دی = half the books · اسفند = the other half · اردیبهشت = all of them ·
#   خرداد = all of them again, before the نهایی exams.
BLOCK_DEADLINE = {'۴': '1405-10-30', '۵': '1405-12-29',
                  '۸': '1406-02-29', '۹': '1406-04-03'}
# MAZ prints **no page range** for مرحله ۹ (page 8: only «جامع شبیه‌ساز نهایی»,
# «خردادماه»). With every page already read by the end of اردیبهشت, the only
# honest reading of the roll-up is «each book again, from the first page the
# year's budget asks for to the last one». These six pairs are exactly that —
# they are the min/max of the 24 rows, not a guess about the book's cover.
ROLLUP_SPAN = {
    'دین و زندگی': (6, 136), 'فارسی': (12, 165), 'عربی': (1, 64),
    'زبان انگلیسی': (15, 99), 'هویت اجتماعی': (2, 90), 'سلامت و بهداشت': (3, 184),
}

problems: list[str] = []
warns: list[str] = []


def bad(msg: str) -> None:
    problems.append(msg)


def warn(msg: str) -> None:
    warns.append(msg)


# ---------------------------------------------------------------------------
# 1) the program, as published
# ---------------------------------------------------------------------------
def load_plan():
    """Every finals box of the published layer, with the day it sits on."""
    boxes, days = [], []
    for f in sorted(DATA.glob('*.json')):
        meta = json.loads(f.read_text())
        assert meta.get('finals_layer'), f'{f.name}: not a finals-layer file'
        for day in meta['days']:
            days.append(day)
            for b in day['boxes']:
                if b.get('subject') != TITLE:
                    continue
                topic = b['topic']
                ranges = re.findall(r'ص([۰-۹]+)(?:–([۰-۹]+))?', topic)
                if not ranges:
                    bad(f'{f.stem} {day["date"]}: no page number in «{topic}»')
                    continue
                a = int(ranges[0][0].translate(FA))
                z = int((ranges[-1][1] or ranges[-1][0]).translate(FA))
                boxes.append(dict(
                    file=f.stem, iso=day['iso'], date=day['date'],
                    day_hours=day['hours'], subject=topic.split('؛')[0].strip(),
                    title=topic, printed=[a, z], stored=list(b['pages']),
                    hours=b['hours'], stage=b.get('stage'), kind=b.get('box_kind')))
    return boxes, days


# ---------------------------------------------------------------------------
# 2) the budget, as MAZ prints it
# ---------------------------------------------------------------------------
def load_budget():
    """The 24 rows of MAZ with a page budget, per (stage, subject)."""
    rows = defaultdict(list)
    for r in MAZ.parse():
        if r['subject'] not in BI.BOOK_INDEX:
            continue            # زیست/شیمی/فیزیک/ریاضی are not in this layer
        if r['first'] is None or r['last'] is None:
            continue            # مرحله ۹ — MAZ prints no page range for it
        rows[(r['stage'], r['subject'])].append((r['first'], r['last'], r['date']))
    return rows


# ---------------------------------------------------------------------------
# 3) the checks
# ---------------------------------------------------------------------------
def check_boxes_exist(boxes, days):
    """No box lost, none duplicated, none orphaned, none outside the calendar."""
    seen = Counter()
    for b in boxes:
        seen[(b['iso'], b['subject'], tuple(b['printed']))] += 1
    for key, n in seen.items():
        if n > 1:
            bad(f'duplicate box: {key[1]} ص{key[2][0]}–{key[2][1]} on {key[0]} '
                f'appears {n} times')
        # a page read twice on the same day under the same subject is the same
        # box written twice; a page read twice on *different* days is legal only
        # across stages (دی/اسفند/خرداد re-read), never inside one stage.
    per_stage = defaultdict(list)
    for b in boxes:
        per_stage[(b['stage'], b['subject'], tuple(b['printed']))].append(b['iso'])
    for (st, subj, pages), isos in per_stage.items():
        if len(isos) > 1:
            bad(f'stage {st} {subj} ص{pages[0]}–{pages[1]} is boxed {len(isos)} '
                f'times ({", ".join(sorted(isos))})')

    if not boxes:
        bad('no finals box at all in data/')
        return

    known_days = {d['iso'] for d in days}
    for b in boxes:
        if b['iso'] not in known_days:
            bad(f'{b["subject"]} ص{b["printed"][0]}–{b["printed"][1]}: '
                f'{b["iso"]} is not a day of the plan')
        if b['stage'] not in STAGE_ORDER:
            bad(f'{b["date"]}: box without a stage')

    # every day's printed hours must be the sum of its boxes
    for d in days:
        total = sum(x.get('hours') or 0 for x in d['boxes'])
        if d['hours'] != total:
            bad(f'{d["date"]}: day says {d["hours"]} h, boxes add to {total} h')
        if d['hours'] > 12:
            bad(f'{d["date"]}: {d["hours"]} h in one day (ceiling is ۱۲)')
        if len(d['boxes']) > 6:
            bad(f'{d["date"]}: {len(d["boxes"])} boxes in one day')


# **what each block is contracted to read** (revision 20).
#
# For مراحل ۱، ۳ and ۴ the contract is simply MAZ's rows, page for page. For the
# two re-cut blocks it is the split the student asked for:
#
#   ۵ = the second half of every book  = ص(دی's last page + 1) … the book's last
#   ۸ = the whole book                 = its first budgeted page … its last
#
# Anything outside that is a real error (a page read twice, a page invented), and
# the checker says so. Anything *missing* from it is also an error.
HALF_START = {'دین و زندگی': 75, 'فارسی': 84, 'عربی': 33,
              'زبان انگلیسی': 60, 'هویت اجتماعی': 43, 'سلامت و بهداشت': 101}


# Where each book's FIRST half ends. This is MAZ's دی table (page ۵), which is
# the only place the publisher draws that line; it is repeated here rather than
# imported from `build_finals.py` on purpose — a checker that reads the build's
# own constants cannot catch a mistake in them.
HALF_END = {'دین و زندگی': 74, 'فارسی': 83, 'عربی': 32,
            'زبان انگلیسی': 59, 'هویت اجتماعی': 42, 'سلامت و بهداشت': 100}


def block_span(stage, subject, budget):
    """The printed page span block `stage` is contracted to cover."""
    half_end = HALF_END[subject]
    lo_all, hi_all = ROLLUP_SPAN[subject]
    if stage == '۴':
        return lo_all, half_end          # first half, exactly MAZ's دی row
    if stage == '۵':
        return half_end + 1, hi_all      # second half
    if stage in ('۸', '۹'):
        return lo_all, hi_all            # the whole book again
    rows = budget.get((stage, subject)) or []
    if not rows:
        return None, None
    return min(r[0] for r in rows), max(r[1] for r in rows)


def check_pages(boxes, budget):
    """Every page of every block covered once, in order, nothing else."""
    by_block = defaultdict(list)
    for b in boxes:
        by_block[(b['stage'], b['subject'])].append(b)

    for (stage, subject), rows in sorted(budget.items()):
        if stage == '۹':
            continue                    # خرداد = exams, not study
        lo, hi = block_span(stage, subject, budget)
        want = {p for p in range(lo, hi + 1)
                if BI.page_kind(subject, p) == 'lesson'}
        got = Counter()
        for b in by_block.get((stage, subject), []):
            for p in range(b['printed'][0], b['printed'][1] + 1):
                got[p] += 1
        over = sorted(p for p, n in got.items() if n > 1)
        if over:
            bad(f'stage {stage} {subject}: pages read twice {over[:10]}')
        missing = sorted(want - set(got))
        if missing:
            bad(f'stage {stage} {subject}: {len(missing)} lesson pages of the '
                f'block span ص{lo}–{hi} never studied {missing[:10]}')
        outside = sorted(p for p in got if p not in want
                         and BI.page_kind(subject, p) != 'non-lesson')
        if outside:
            bad(f'stage {stage} {subject}: pages studied outside the block '
                f'span ص{lo}–{hi} {outside[:10]}')
        blank = sorted(p for p in got if BI.page_kind(subject, p) == 'non-lesson')
        if blank:
            warn(f'stage {stage} {subject}: box spans the non-lesson page(s) '
                 f'{blank} (a chapter divider read as part of the sitting)')

    # the same, in reading order. What is compared is the **lesson** pages
    # (chapter dividers are not read anywhere, and a box may print a divider
    # as its boundary — «ص۹۱–۱۰۰» then «ص۱۰۶–۱۲۰» skips ص۱۰۱–۱۰۵, of which
    # only ص۱۰۲–۱۰۵ are lesson pages … that would be a real gap), so the page
    # sets are compared directly instead of the printed numbers.
    for (stage, subject), lst in by_block.items():
        seq = sorted(lst, key=lambda b: (b['iso'], b['printed'][0]))
        for prev, cur in zip(seq, seq[1:]):
            tail = {p for p in range(prev['printed'][0], prev['printed'][1] + 1)
                    if BI.page_kind(subject, p) == 'lesson'}
            head = {p for p in range(cur['printed'][0], cur['printed'][1] + 1)
                    if BI.page_kind(subject, p) == 'lesson'}
            if head & tail:
                bad(f'stage {stage} {subject}: ص{sorted(head & tail)[0]} is read '
                    f'in both the box of {prev["date"]} and the box of '
                    f'{cur["date"]}')
            elif tail and head and max(tail) + 1 != min(head):
                lost = [p for p in range(max(tail) + 1, min(head))
                        if BI.page_kind(subject, p) == 'lesson']
                if lost:
                    bad(f'stage {stage} {subject}: ص{lost[0]}–{lost[-1]} falls '
                        f'between the boxes of {prev["date"]} and {cur["date"]}')

    # ---- خرداد: a second دی, on the WHOLE book ----
    # «خرداد دقیق شبیه دی ماه باشه با این تفاوت که کل کتابا مرور میشه» — the
    # student's instruction, which replaced the earlier «خرداد خالی بماند».
    for subject in BI.BOOK_INDEX:
        lst = by_block.get(('۹', subject), [])
        if not lst:
            bad(f'stage ۹ {subject}: no خرداد pass at all')
            continue
        want_lo, want_hi = ROLLUP_SPAN[subject]
        lo = min(b['printed'][0] for b in lst)
        hi = max(b['printed'][1] for b in lst)
        if (lo, hi) != (want_lo, want_hi):
            bad(f'stage ۹ {subject}: covers ص{lo}–{hi}; خرداد must be the whole '
                f'book ص{want_lo}–{want_hi}')
        got = Counter()
        for b in lst:
            for p in range(b['printed'][0], b['printed'][1] + 1):
                got[p] += 1
        dup = sorted(p for p, n in got.items() if n > 1)
        if dup:
            bad(f'stage ۹ {subject}: pages read twice in خرداد {dup[:10]}')
        miss = [p for p in range(want_lo, want_hi + 1)
                if BI.page_kind(subject, p) == 'lesson' and p not in got]
        if miss:
            bad(f'stage ۹ {subject}: {len(miss)} lesson pages never revisited '
                f'in خرداد {miss[:10]}')


def check_passes(boxes):
    """Each page must be read exactly the number of times the plan promises.

    **The failure this catches** (asked by name: «مثل زبان سه تا درس ننوشته
    باشی»): block ۴ and block ۵ together must cover each book *once*, end to
    end; block ۸ once more; block ۹ once more. So every page is read **۳ times**
    — never ۲, never ۴. A page read twice is a book read in fewer sittings than
    the plan claims; a page read four times is a duplicate the student pays for.

    Stages ۱ and ۳ are extra (they are the first read, before دی), so a page
    that appears there is read once more; that is why only the four passes are
    compared with each other.
    """
    seen = defaultdict(lambda: defaultdict(int))     # book -> page -> passes
    for b in boxes:
        for p in range(b['printed'][0], b['printed'][1] + 1):
            seen[b['subject']][(b['stage'], p)] += 1
    for subject, pmap in seen.items():
        passes = defaultdict(set)
        for (stage, page), n in pmap.items():
            # a chapter divider is not a lesson: it may fall inside one pass's
            # printed span and outside another's, and that is not a duplicate
            if BI.page_kind(subject, page) != 'lesson':
                continue
            passes[page].add(stage)
        # A page is read **۳** times if it was never in مهر/آذر, and **۵**
        # times if it was there too: the first read (۱ or ۳), دی or اسفند,
        # اردیبهشت, خرداد — and the lessons that both ۱ and ۳ cover add one
        # more, which is MAZ's own overlap and not a duplicate.
        odd = {}
        for p, v in passes.items():
            extra = len(v & {'۱', '۳'})
            want = 3 + extra
            if len(v) != want:
                odd[p] = (len(v), want)
        if odd:
            p0 = sorted(odd)[0]
            got, want = odd[p0]
            bad(f'{subject}: ص{p0} is read {got} time(s), the plan promises '
                f'{want} — passes {sorted(passes[p0])}')
        # the two halves must not overlap and must not leave a hole
        first = {p for p, v in passes.items() if v & {'۴', '۵'}}
        if first:
            lo, hi = min(first), max(first)
            hole = [p for p in range(lo, hi + 1)
                    if p not in first and BI.page_kind(subject, p) == 'lesson']
            if hole:
                bad(f'{subject}: the two halves leave ص{hole[0]}–{hole[-1]} unread')
        dup = [p for p, v in passes.items()
               if len(v & {'۴', '۵'}) > 1]
        if dup:
            bad(f'{subject}: ص{dup[0]} is read in BOTH halves — دی and اسفند '
                f'overlap')


def check_order(boxes):
    """A book is never read backwards, in any stage."""
    by = defaultdict(list)
    for b in boxes:
        by[(b['stage'], b['subject'])].append(b)
    for (stage, subject), lst in by.items():
        seq = sorted(lst, key=lambda b: b['iso'])
        for prev, cur in zip(seq, seq[1:]):
            if cur['printed'][0] <= prev['printed'][1]:
                bad(f'stage {stage} {subject}: ص{cur["printed"][0]} on '
                    f'{cur["date"]} is not after ص{prev["printed"][1]} on '
                    f'{prev["date"]} — read backwards')
        same_day = Counter(b['iso'] for b in lst)
        for iso, n in same_day.items():
            if n > 1:
                bad(f'stage {stage} {subject}: {n} boxes on {iso}')


# مرحله ۴'s table on page ۵ has **no تاریخ column at all** — only a single
# «دروس» column. Its only date is the header sentence, «آزمون‌های تمام دروس
# اختصاصی و عمومی از تاریخ ۱ تا ۱۸ دی‌ماه … فعال هستند». MAZ_SOURCE.md ص۵ and
# ISSUES.md both record this; the checker must not invent a per-subject day.
STAGE4_DAY = '18 دی'


def check_dates(boxes, budget):
    """No box after the deadline that governs it, none before its block opens.

    **Which deadline governs a box?** (revision 20)

    For مراحل ۱، ۳ and ۴ it is MAZ's own day for that row — ۱۹ آبان، ۱۸ دی …
    That is unchanged.

    For blocks ۵ and ۸ it is **the end of the block**, not MAZ's م۵ day. م۵ and
    م۸ cover the *same* second-half pages; م۸ is the exam that actually tests
    them, and it is printed for اردیبهشت, not اسفند. Reading ص80–104 of دین on
    ۲۳ اسفند is therefore early by م۸'s calendar and late by م۵'s — and م۵'s
    date is unusable for a plan whose whole point is «نصف دوم تا اسفند». The
    binding constraint the student cares about is «تا آخر اسفند نصف دوم تمام
    شود», which is what `BLOCK_DEADLINE` holds.
    """
    deadline = {}
    for (stage, subject), rows in budget.items():
        days = [d for _, _, d in rows if d]
        if days:
            deadline[(stage, subject)] = days     # printed like «19 آبان»
        elif stage == '۴':
            deadline[(stage, subject)] = [STAGE4_DAY]
    for b in boxes:
        st = b['stage']
        if not st:
            continue
        if not (WINDOW_OPEN[st] < b['iso'] <= WINDOW_CLOSE[st]):
            bad(f'{b["date"]}: box of stage {st} outside its block '
                f'({WINDOW_OPEN[st]} → {WINDOW_CLOSE[st]})')
        if st in BLOCK_DEADLINE:
            want = BLOCK_DEADLINE[st]
            if b['iso'] > want:
                bad(f'{b["date"]}: stage {st} box after the block deadline {want}')
            continue
        label = deadline.get((st, b['subject']))
        if label is None:
            bad(f'{b["date"]}: {b["subject"]} has no MAZ row in stage {st}')
            continue
        # «19 آبان» → the ISO day MAZ means; compare on the printed day string
        want = maz_day_iso(label[0])
        if want and b['iso'] >= want:
            bad(f'{b["date"]}: {b["subject"]} stage {st} is read on or after '
                f'the MAZ day {label[0]} ({want})')


_FA_MONTH_DAY = {}
for _m, _j in zip(
        ['فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور',
         'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند'],
        [[1, 31], [2, 31], [3, 31], [4, 31], [5, 31], [6, 31],
         [7, 30], [8, 30], [9, 30], [10, 30], [11, 30], [12, 29]]):
    _FA_MONTH_DAY[_m] = _j


def maz_day_iso(label):
    """«19 آبان» (no year) → the ISO date in 1405-07…1406-04."""
    m = re.fullmatch(r'(\d+)\s*(\S+)', label.replace('‌', '').strip())
    if not m:
        return None
    day, month = int(m.group(1)), m.group(2)
    if month not in _FA_MONTH_DAY:
        return None
    mon = _FA_MONTH_DAY[month][0]
    year = 1405 if mon <= 6 else 1405      # مهر..اسفند are 1405
    if mon >= 10:
        year = 1405                        # دی/بهمن/اسفند of 1405
    elif mon <= 6:
        year = 1406                        # فروردین..شهریور of 1406
    return f'{year}-{mon:02d}-{day:02d}'


def check_light_days(boxes, days):
    """A ۷-hour day must not be skipped in favour of a ۹-hour one.

    **This is the check that was missing.** The build prefers the lighter day,
    but the preference is only a cost in a flow, and for twenty revisions its
    weight was lower than the «stay near the ideal day» term: the published
    plan put **۳۳ boxes on ۹-hour days while ۶۵ ۷-hour days sat empty** — the
    exact complaint «روزهایی ۷ ساعت هستند ولی هیچ باکسی ندارند، ولی رفتی روزهایی
    رو پر کردی که ۱۰ ساعته رو کردی». A flow weight cannot be trusted to encode
    a promise; the promise is checked here instead.

    The rule: the number of boxes on ۸- or ۹-hour days may not exceed a quarter
    of all boxes. It is not zero — a ۹-hour day that is the *only* day left in a
    window still has to take its box — but it can never again be a third of the
    plan.
    """
    # the day's own hours include its finals boxes, so the base is the total
    # minus the box being counted — that is what «۷ ساعت است» means
    by_iso = {d['iso']: d for d in days}
    TITLE = 'دروس نهایی'
    tally = Counter()
    for b in boxes:
        d = by_iso.get(b['iso'])
        if d is not None:
            base = d['hours'] - sum(x.get('hours') or 0 for x in d['boxes']
                                    if x.get('subject') == TITLE)
            tally[base] += 1
    heavy = tally.get(8, 0) + tally.get(9, 0)
    if boxes:
        share = heavy / len(boxes)
        if share > 0.25:
            bad(f'{heavy} of {len(boxes)} boxes ({share:.0%}) sit on ۸- or '
                f'۹-hour days while ۷-hour days are free — the light-day '
                f'preference has been overridden by the spread term')
    return tally


def check_hours(boxes):
    """۱ ساعت = ۱۵ صفحه؛ each box ۱–۳ hours and matching its pages."""
    for b in boxes:
        n = b['printed'][1] - b['printed'][0] + 1
        if not (1 <= b['hours'] <= 3):
            bad(f'{b["date"]}: box of {n} pages has {b["hours"]} h (limit ۱–۳)')
        expect = max(1, min(3, round(n / PAGES_PER_HOUR)))
        if b['hours'] != expect:
            bad(f'{b["date"]}: {n} pages but {b["hours"]} h; at ۱۵ صفحه/ساعت '
                f'it should be {expect} h')
        if n > 3 * PAGES_PER_HOUR + 1:
            bad(f'{b["date"]}: {n} pages in one box (max ۴۶)')
        if b['printed'] != b['stored']:
            bad(f'{b["date"]}: printed ص{b["printed"][0]}–{b["printed"][1]} but '
                f'stored {b["stored"]}')
        if b['kind'] != 'study':
            bad(f'{b["date"]}: box kind «{b["kind"]}» (only study is allowed)')


def check_titles(boxes):
    """The «درس» printed on a box must be what really sits on those pages."""
    for b in boxes:
        real = [t for _, _, t in BI.units_in(b['subject'], *b['printed'])]
        claimed = [c.split('؛')[0].strip()
                   for c in b['title'].split('؛', 1)[1].split('·')
                   if c.strip()] if '؛' in b['title'] else []
        if claimed != real:
            bad(f'{b["date"]}: {b["subject"]} ص{b["printed"][0]}–'
                f'{b["printed"][1]} labelled {claimed} but the book has {real}')


def main():
    boxes, days = load_plan()
    budget = load_budget()
    check_boxes_exist(boxes, days)
    check_pages(boxes, budget)
    check_order(boxes)
    check_dates(boxes, budget)
    check_passes(boxes)
    check_hours(boxes)
    check_light_days(boxes, days)
    check_titles(boxes)

    rows = sum(len(v) for v in budget.values())
    pages = sum(b['printed'][1] - b['printed'][0] + 1 for b in boxes)
    print(f'MAZ rows checked      : {rows} (page budgets) + 6 roll-up rows')
    print(f'boxes in the calendar : {len(boxes)}')
    print(f'page-reads            : {pages}')
    print(f'days carrying a box   : {len({b["iso"] for b in boxes})} of {len(days)}')
    print(f'stages                : '
          + ', '.join(f'{s}:{sum(1 for b in boxes if b["stage"] == s)}'
                      for s in STAGE_ORDER))
    print(f'problems: {len(problems)}   warnings: {len(warns)}')
    for m in problems:
        print(' -', m)
    if '-v' in sys.argv:
        for m in warns:
            print(' ~', m)
    if problems or ('--strict' in sys.argv and warns):
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
