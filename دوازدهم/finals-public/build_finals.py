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
WIN_OPEN = {'۱': '1405-07-04', '۳': '1405-08-25', '۴': '1405-09-29',
            '۵': '1405-10-28', '۸': '1405-12-13'}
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
    """Stage-window scheduler (revision 4).

    MAZ's budget is a list of **windows**, not a wish-list. Stage k owns the days
    between exam(k-1) and exam(k), and its pages must be studied inside that
    window. The previous build ignored the windows: it read the whole of سلامت و
    بهداشت by آذر, so by دی there was almost nothing left and the دی file showed
    three subjects instead of six.

    Inside a window the chunks are interleaved over the subjects, so **every week
    of the window carries every subject of the stage**. A chunk studied in week
    `w` is reviewed in week `w + 1`, on the same weekday when that day is free.
    A day takes one box, and a second only on a 7-hour day (which lands on 9 h).
    """
    ids, metas = load()
    weeks = calendar(ids, metas)
    n = len(weeks)
    read_upto = {b: BOOK_START[b] - 1 for b in PUBLIC}
    for w in weeks:
        for d in w['days']:
            d['capacity'] = 1 + d['spare']

    def slots(t):
        return sum(d['capacity'] - len(d['boxes']) for d in weeks[t]['days'])

    def week_stage(w):
        """The MAZ stage a week belongs to, by its first day."""
        iso = w['days'][0]['iso']
        for st in STAGE_ORDER:
            if iso < STAGE_EXAM[st]:
                return st
        return None

    stage_of_week = {t: week_stage(w) for t, w in enumerate(weeks)}

    study_weeks, chunks = {}, {}
    per_week = defaultdict(list)        # week -> [(book, a, b)] quota for that week
    for stage in STAGE_ORDER:
        ws = [t for t, w in enumerate(weeks)
              if stage_of_week[t] == stage and t < n - 1]
        if not ws:
            continue
        study_weeks[stage] = ws
        owed = []
        for st, ex, book, a, b in STAGES:
            if st != stage:
                continue
            lo = max(a, read_upto[book] + 1)
            if lo <= b:
                owed.append((book, lo, b))
        if not owed:
            continue
        pages = sum(b - a + 1 for _, a, b in owed)
        exam = STAGE_EXAM[stage]
        # real capacity of a week = its days strictly before the exam (a week can
        # straddle the exam date, e.g. ۲۵ اردیبهشت is the exam itself)
        cap = [sum(1 + (d['spare'] if d['iso'] < exam else 0)
                   for d in weeks[t]['days'] if d['iso'] < exam) for t in ws]
        # Every study box comes back as a review box the next week, so the
        # window can hold at most `total_cap / 2` study boxes — that is the
        # binding constraint, not the page count.
        total_cap = sum(cap)
        max_chunks = max(1, (total_cap - len(ws)) // 2)
        want = max(1, min(max_chunks, ceil(pages / 4)))
        size = max(4, min(14, ceil(pages / want)))
        # spread the study boxes over the weeks, leaving each week about half of
        # its days for the reviews
        allowance = [max(1, min(c // 2, total_cap // 2 // len(ws))) for c in cap]
        # one queue per book, then interleave: if the queue were simply cut into
        # contiguous blocks, the first weeks would get all of one book and the
        # last weeks another, and the دی sheet would again miss subjects.
        lanes = {}
        for book, a, b in owed:
            k = max(1, ceil((b - a + 1) / size))
            lanes[book] = [(book, ra, rb) for ra, rb in split_range(a, b, k)]
            read_upto[book] = b
        # weighted interleave: the book with the most chunks left goes next, so a
        # 165-page فارسی and a 64-page عربی spread over the same weeks instead of
        # فارسی taking the whole tail
        queue = []
        while any(lanes.values()):
            book = max((b for b in lanes if lanes[b]),
                       key=lambda b: (len(lanes[b]), -PUBLIC.index(b)))
            queue.append(lanes[book].pop(0))
        # spread the queue over the weeks of the window, proportional to slots
        total = sum(allowance)
        # hand out the chunks so that no week is over its allowance and the
        # last week is not left holding the whole tail of one book
        taken = 0
        for i, t in enumerate(ws):
            if i == len(ws) - 1:
                k = len(queue) - taken
            else:
                k = int(round(len(queue) * allowance[i] / total))
                k = min(k, allowance[i], len(queue) - taken)
            per_week[t] = queue[taken:taken + k]
            taken += k
        # if the last week is over its allowance, push the tail back to earlier
        # weeks that still have room, keeping every book's order
        for i in range(len(ws) - 2, -1, -1):
            if len(per_week[ws[-1]]) <= allowance[-1]:
                break
            room = allowance[i] - len(per_week[ws[i]])
            if room <= 0:
                continue
            last = per_week[ws[-1]]
            move = last[len(last) - min(room, len(last) - allowance[-1]):]
            if not move:
                continue
            per_week[ws[-1]] = last[:len(last) - len(move)]
            per_week[ws[i]] = per_week[ws[i]] + move
        if taken < len(queue):                 # anything left spills forward
            for t in ws:
                room = allowance[ws.index(t)] - len(per_week.get(t, []))
                if room <= 0:
                    continue
                take = min(room, len(queue) - taken)
                per_week[t] = per_week.get(t, []) + queue[taken:taken + take]
                taken += take
                if taken >= len(queue):
                    break
        assert taken == len(queue), f'stage {stage}: {len(queue) - taken} chunks left'

    # ---- place: week by week, reviews first, then the stage's new pages
    pending = []                       # [(unit, weekday, target_week)]
    for t, w in enumerate(weeks):
        # 1) the reviews promised to this week (they always have the first claim
        #    on the week's free days; a week never gets more new pages than it
        #    has days left after them)
        due = [x for x in pending if x[2] == t]
        pending = [x for x in pending if x[2] != t]
        for unit, wd, _ in due:
            # the rule is «the next week», not «six days»: the same weekday when
            # it is free (exactly 7 days), otherwise any free day of this week
            di = place(w, 'review', unit, prefer_weekday=wd)
            if di is None:
                di = place(w, 'review', unit, second=True)
            if di is None:
                raise AssertionError(f'week {t + 1}: review did not fit')
        # 2) the new pages owed by this week. The quota is a target, not a cap:
        #    the week uses whatever free days the reviews left, and anything that
        #    does not fit moves to the next week of the same stage.
        carry = []
        for book, a, b in per_week.get(t, []):
            unit = dict(book=book, first=a, last=b, stage=stage_of_week[t])
            exam = STAGE_EXAM.get(stage_of_week[t])
            di = place(w, 'study', unit, before=exam)          # an empty day first
            if di is None:
                di = place(w, 'study', unit, second=True, before=exam)
            if di is None:
                carry.append((book, a, b))
                continue
            pending.append((unit, di, t + 1))
        if carry:
            nxt = next((x for x in sorted(per_week) if x > t), None)
            if nxt is None:
                raise AssertionError(f'week {t + 1}: {len(carry)} ranges with nowhere to go')
            per_week[nxt] = carry + per_week[nxt]

    left = {s: len(v) for s, v in chunks.items() if v}

    # any review that could not be placed yet goes to the next week with room
    for unit, wd, t in pending:
        placed = False
        for t2 in range(t, n):
            di = place(weeks[t2], 'review', unit, prefer_weekday=wd)
            if di is not None:
                placed = True
                break
            di = place(weeks[t2], 'review', unit, second=True)
            if di is not None:
                placed = True
                break
        if not placed:
            raise AssertionError(f'no room for the review of {unit}')

    # ---- Khordad: the MAZ budget ends by 29 Ordibehesht, the school exams are
    # in Khordad. The remaining free days get a consolidation pass over the same
    # pages, in book order — one box a day, no new page invented.
    allc = [(bx['unit']['book'], bx['unit']['first'], bx['unit']['last'])
            for w in weeks for d in w['days'] for bx in d['boxes']
            if bx['kind'] == 'study']
    # interleave the consolidation by subject as well, so a Khordad week is not
    # nine boxes of one book
    lanes = defaultdict(list)
    for c in allc:
        lanes[c[0]].append(c)
    allc = []
    while any(lanes.values()):
        book = max((b for b in lanes if lanes[b]),
                   key=lambda b: (len(lanes[b]), -PUBLIC.index(b)))
        allc.append(lanes[book].pop(0))
    # the consolidation only starts after the last study box: a review of pages
    # that have not been studied yet would be nonsense on the student's sheet
    last_study = max((d['iso'] for w in weeks for d in w['days'] for bx in d['boxes']
                      if bx['kind'] == 'study'), default='')
    cyc = allc[:]
    for t, w in enumerate(weeks):
        for d in w['days']:
            if d['iso'] <= last_study:
                continue
            while len(d['boxes']) < d['capacity'] and cyc:
                book, a, b = cyc.pop(0)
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
                    review = kind != 'study'
                    book = u['book']
                    # a span that runs over a chapter-divider page is clamped to
                    # the lesson pages it really contains, so that `pages` and the
                    # printed «درس …؛ صa–b» always say the same thing
                    real = BI_units_in(book, u['first'], u['last'])
                    if not real:
                        continue          # nothing but front matter / a divider
                    lo, hi = u['first'], u['last']   # the budget's own span …
                    pages = [lo, hi]
                    for k in range(u['first'], u['last'] + 1):
                        # … trimmed to the lesson pages, but never across a page
                        # that belongs to no lesson (a chapter divider): a box is
                        # one unbroken read, so ص92–101 keeps ص101 and says so
                        if page_kind(book, k) == 'non-lesson' and k not in (u['first'], u['last']):
                            pages = [real[0][0], real[-1][1]]
                            break
                    lo, hi = pages
                    head = ('مرور ' if review else '') + book
                    d['boxes'].append(dict(
                        subject=TITLE,
                        topic=f'{head}؛ {segment(book, lo, hi)}',
                        detail=('مرور هفتهٔ بعد' if kind == 'review'
                                else 'جمع‌بندی پیش از امتحان' if kind == 'extra'
                                else 'جمع‌بندی تشریحی؛ متن و تمرین'),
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
