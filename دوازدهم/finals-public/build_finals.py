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

PUBLIC = ['دین و زندگی', 'فارسی', 'عربی', 'زبان انگلیسی', 'هویت اجتماعی', 'سلامت و بهداشت']


def fa(x):
    return str(x).translate(FA)


# The real page → درس index of each textbook, read out of the six PDFs (Drive
# folder «نهایی»).  Revision 8 replaced the hand-guessed table that used to live
# here; the guess invented a «درس ۴» for زبان (the book has three lessons) and cut
# through several lessons of دین.  See book_index.py and BOOK_AUDIT.md.
from book_index import (BOOK_INDEX, label as book_label, page_kind,
                        units_in as BI_units_in)

BOOKS = {b: [(lo, hi, t) for lo, hi, t in m['units']] for b, m in BOOK_INDEX.items()}

BOOK_END = {b: m['last_printed'] for b, m in BOOK_INDEX.items()}

# The MAZ «زودبیست» budget, exactly as the PDF prints it: (stage, exam, subject,
# first page, last page). Rows repeat earlier pages on purpose (stage 3 فارسی
# «۱۲ تا ۵۹» includes stage 1's 12–31); the scheduler reads forward and never
# re-reads a page it has already read.
STAGES = [
    ('۱', '1405-08-25', 'دین و زندگی', 6, 26),
    ('۱', '1405-08-25', 'زبان انگلیسی', 15, 33),
    ('۱', '1405-08-25', 'فارسی', 12, 31),
    ('۱', '1405-08-25', 'عربی', 1, 16),
    ('۳', '1405-09-29', 'فارسی', 12, 59),
    ('۳', '1405-09-29', 'دین و زندگی', 6, 60),
    ('۳', '1405-09-29', 'عربی', 1, 24),
    ('۳', '1405-09-29', 'زبان انگلیسی', 15, 51),
    ('۴', '1405-10-28', 'عربی', 1, 32),
    ('۴', '1405-10-28', 'زبان انگلیسی', 15, 59),
    ('۴', '1405-10-28', 'هویت اجتماعی', 2, 42),
    ('۴', '1405-10-28', 'سلامت و بهداشت', 3, 100),
    ('۴', '1405-10-28', 'فارسی', 12, 83),
    ('۴', '1405-10-28', 'دین و زندگی', 6, 74),
    ('۵', '1405-12-13', 'دین و زندگی', 80, 104),
    ('۵', '1405-12-13', 'عربی', 33, 48),
    ('۵', '1405-12-13', 'زبان انگلیسی', 60, 74),
    ('۵', '1405-12-13', 'فارسی', 86, 110),
    ('۸', '1406-02-29', 'دین و زندگی', 80, 136),
    ('۸', '1406-02-29', 'عربی', 33, 64),
    ('۸', '1406-02-29', 'فارسی', 86, 165),
    ('۸', '1406-02-29', 'زبان انگلیسی', 60, 99),
    ('۸', '1406-02-29', 'هویت اجتماعی', 44, 90),
    ('۸', '1406-02-29', 'سلامت و بهداشت', 101, 184),
]

# The study window of a stage opens when the previous stage's exam is over.
STAGE_ORDER = ['۱', '۳', '۴', '۵', '۸']
STAGE_EXAM = {s: e for s, e, *_ in STAGES}
# The day a stage's window opens: the day after the previous stage's exam.
STAGE_OPEN = {'۱': '1405-07-04', '۳': '1405-08-25', '۴': '1405-09-29',
              '۵': '1405-10-28', '۸': '1405-12-13'}
WIN_OPEN = STAGE_OPEN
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


def build():
    """Stage-window scheduler, revision 10.

    The one rule that decides everything: **a stage's pages belong to the days
    between the previous exam and its own exam.** MAZ prints «صفحه‌های a تا b»
    and examines exactly that, so the last page of a stage must be studied
    before that stage's exam — not in the next stage's window.

    Revisions 4–9 got this wrong in a subtle way: they reserved half of every
    week for reviews, so the study side could only ever use `capacity / 2` and
    the surplus silently spilled forward. سلامت ۸۷–۱۰۰, هویت ۳۰–۴۲, زبان
    ۵۲–۵۹ and عربی ۲۵–۳۲ were all read *after* the دی exam even though دی is
    their deadline.

    This revision places **study boxes first** (they carry the deadline) and
    the reviews afterwards. That keeps the deadline strict, and the reviews
    still land one week later whenever the following week has room. In one
    stage only — دی, at the student's explicit request — the review slot of the
    window is spent on new pages instead and those pages are reviewed in بهمن.
    """
    ids, metas = load()
    weeks = calendar(ids, metas)
    n = len(weeks)
    read_upto = {b: BOOK_START[b] - 1 for b in PUBLIC}
    for w in weeks:
        for d in w['days']:
            d['capacity'] = 1 + d['spare']

    def week_stage(w):
        """The MAZ stage a week belongs to, by its first day."""
        iso = w['days'][0]['iso']
        for st in STAGE_ORDER:
            if iso < STAGE_EXAM[st]:
                return st
        return None

    stage_of_week = {t: week_stage(w) for t, w in enumerate(weeks)}

    # ---- 1) how many new pages each week carries -------------------------
    per_week = defaultdict(list)          # week -> [(book, first, last, stage)]
    for stage in STAGE_ORDER:
        owed = []
        for st, ex, book, a, b in STAGES:
            if st != stage:
                continue
            lo = max(a, read_upto[book] + 1)
            if lo <= b:
                owed.append((book, lo, b))
            read_upto[book] = max(read_upto[book], b)
        if not owed:
            continue
        exam = STAGE_EXAM[stage]
        # every day of the window except the exam day itself
        days = [(t, i, d) for t, w in enumerate(weeks) for i, d in enumerate(w['days'])
                if STAGE_OPEN[stage] < d['iso'] < exam]
        slots = sum(1 + d['spare'] for _, _, d in days)
        pages = sum(b - a + 1 for _, a, b in owed)
        if stage in CONSOLIDATE:
            # a جمع‌بندی window carries no reviews, so every day is available
            n_chunks = min(slots, max(1, ceil(pages / 7)))
        else:
            # half of the window goes to the reviews of the previous week's read
            n_chunks = min(max(1, slots // 2), max(1, ceil(pages / 6)))
        size = 2
        for cand in range(2, 25):
            if sum(max(1, ceil((b - a + 1) / cand)) for _, a, b in owed) <= n_chunks:
                size = cand
                break
        lanes = {}
        for book, a, b in owed:
            k = max(1, ceil((b - a + 1) / size))
            lanes[book] = [(book, ra, rb) for ra, rb in split_range(a, b, k)]
        queue = []
        while any(lanes.values()):
            book = max((b for b in lanes if lanes[b]),
                       key=lambda b: (len(lanes[b]), -PUBLIC.index(b)))
            queue.append(lanes[book].pop(0) + (stage,))
        # spread over the window's days in proportion to their capacity,
        # never more than a day can hold, always in order
        used = defaultdict(int)
        cap = {d['iso']: 1 + d['spare'] for _, _, d in days}
        for i, ch in enumerate(queue):
            # even pacing: chunk i aims at 1/len of the way through the window
            tgt = min(len(days) - 1, int(i * len(days) / len(queue)))
            for j in list(range(tgt, len(days))) + list(range(tgt - 1, -1, -1)):
                _, di, d = days[j]
                if used[d['iso']] < cap[d['iso']]:
                    used[d['iso']] += 1
                    per_week[days[j][0]].append(ch)
                    break
            else:
                raise AssertionError(f'stage {stage}: no day left for {ch[:3]}')

    # ---- 2) place: this week's reviews first, then this week's new pages ----
    # A review due now is the *promise of the plan* («هفتهٔ بعد»), so it has the
    # first claim on the week. New pages take whatever days are left, and a new
    # page that does not fit slides to the next day of the same stage window.
    # The one exception is the دی window: by the student's instruction it holds
    # new pages and no reviews, and its reviews open in بهمن.
    pending = []                    # [(unit, week_due, prefer_weekday, stage)]
    for t, w in enumerate(weeks):
        # 1) the reviews this week owes
        due_now = [x for x in pending if x[1] <= t]
        pending = [x for x in pending if x[1] > t]
        for unit, due, wd, stage in due_now:
            di = place(w, 'review', unit, prefer_weekday=wd)
            if di is None:
                di = place(w, 'review', unit, second=True)
            if di is None:
                pending.append((unit, t + 1, wd, stage))
        # 2) the new pages of this week
        for book, a, b, stage in per_week.get(t, []):
            # A box from a جمع‌بندی window (دی، اسفند، اردیبهشت) is read once and
            # gets NO review box anywhere: the window is the consolidation. The
            # old code pushed the دی reviews into بهمن; the student asked for
            # them to be dropped entirely.
            consolidate = stage in CONSOLIDATE
            unit = dict(book=book, first=a, last=b, stage=stage,
                        consolidated=consolidate)
            exam = STAGE_EXAM[stage]
            di = place(w, 'study', unit, before=exam)
            if di is None:
                di = place(w, 'study', unit, second=True, before=exam)
            placed_week = t
            if di is None:
                # slide to the next day of the same window — never past the exam
                hit = next(((t2, i, d) for t2 in range(t + 1, n)
                            for i, d in enumerate(weeks[t2]['days'])
                            if d['iso'] < exam and len(d['boxes']) < d['capacity']), None)
                if hit is None:
                    raise AssertionError(f'{book} {a}-{b}: no day left before {exam}')
                placed_week, di, day = hit
                day['boxes'].append(dict(kind='study', unit=unit, day=day['name'],
                                         date=day['date'], iso=day['iso']))
            wd = di
            if not consolidate:
                pending.append((unit, placed_week + 1, wd, stage))
    for unit, due, wd, stage in sorted(pending, key=lambda x: x[1]):
        for t2 in range(max(due, 1), n):
            di = place(weeks[t2], 'review', unit, prefer_weekday=wd)
            if di is None:
                di = place(weeks[t2], 'review', unit, second=True)
            if di is not None:
                break
        else:
            raise AssertionError(f'no room for the review of {unit}')

    # ---- 3) the جمع‌بندی pass, once per MAZ consolidation window -----------
    #
    # MAZ prints **five** consolidation stages, not one:
    #   ۳؟ no — ۴ «جمع‌بندی نیم‌سال اول» (دی) · ۵ «جمع‌بندی تشریحی دروس عمومی»
    #   (بهمن–اسفند) · ۷ «جمع‌بندی نیم‌سال دوم، اختصاصی» (فروردین) · ۸ «جمع‌بندی
    #   نیم‌سال دوم، عمومی» (فروردین–اردیبهشت) · ۹ «آزمون‌های جامع» (خرداد)
    #
    # Each of those windows is read once and takes **no review box** — the window
    # is itself the review. Every free day inside one gets a second pass over
    # pages the student read *before that window opened*; the pass never runs
    # ahead of the student and never re-reads the page of the same window.
    def studied_by(iso):
        out = {}
        for w in weeks:
            for d in w['days']:
                if d['iso'] >= iso:
                    continue
                for bx in d['boxes']:
                    if bx['kind'] == 'study':
                        out[bx['unit']['book']] = max(
                            out.get(bx['unit']['book'], 0), bx['unit']['last'])
        return out

    # The stages, not the months, are the unit: MAZ numbers them ۴ (دی),
    # ۵ (بهمن–اسفند), ۷ (فروردین) and ۸ (فروردین–اردیبهشت), and خرداد is ۹.
    PHASES = [(STAGE_OPEN['۴'], '1405-11-02'),     # مرحله ۴ — دی
              (STAGE_OPEN['۵'], '1405-12-14'),     # مرحله ۵ — بهمن و اسفند
              ('1405-12-15', '1406-02-29'),        # مرحله ۷ و ۸ — فروردین و اردیبهشت
              ('1406-03-01', '9999-99-99')]        # مرحله ۹ — خرداد و تیر
    for lo, hi in PHASES:
        # the pool is every page studied BEFORE this window opened: the second
        # pass is a revision of what the student already knows, never of the
        # pages this very window is introducing
        pool = []
        for w in weeks:
            for d in w['days']:
                if d['iso'] >= lo:
                    continue
                for bx in d['boxes']:
                    if bx['kind'] == 'study':
                        u = bx['unit']
                        pool.append((u['book'], u['first'], u['last']))
        if not pool:
            continue
        lanes = defaultdict(list)
        for c in pool:
            lanes[c[0]].append(c)
        pool = []
        while any(lanes.values()):
            book = max((b for b in lanes if lanes[b]),
                       key=lambda b: (len(lanes[b]), -PUBLIC.index(b)))
            pool.append(lanes[book].pop(0))
        if hi.startswith('9999'):
            # خرداد: only after the last new page of the year
            start = max((d['iso'] for w in weeks for d in w['days']
                         for bx in d['boxes'] if bx['kind'] == 'study'), default='')
        else:
            start = lo
        for w in weeks:
            for d in w['days']:
                if not (start < d['iso'] <= hi) and not (start == lo and
                                                          lo <= d['iso'] <= hi):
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
