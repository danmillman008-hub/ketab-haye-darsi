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


# (first page, last page, chapter title) — chapter boundaries of each textbook
BOOKS = {
    'دین و زندگی': [(1, 26, 'درس ۱–۲'), (27, 60, 'درس ۳–۵'), (61, 104, 'درس ۶–۸'),
                    (105, 136, 'درس ۹–۱۰')],
    'فارسی': [(1, 59, 'درس ۱–۵'), (60, 110, 'درس ۶–۱۰'), (111, 140, 'درس ۱۱–۱۳'),
              (141, 165, 'درس ۱۴–۱۸')],
    'عربی': [(1, 32, 'درس ۱–۲'), (33, 48, 'درس ۳'), (49, 64, 'درس ۴')],
    'زبان انگلیسی': [(1, 59, 'درس ۱–۲'), (60, 74, 'درس ۳'), (75, 99, 'درس ۴')],
    'هویت اجتماعی': [(1, 44, 'درس ۱–۵'), (45, 90, 'درس ۶–۱۰')],
    'سلامت و بهداشت': [(1, 100, 'درس ۱–۸'), (101, 184, 'درس ۹–۱۴')],
}

BOOK_END = {'دین و زندگی': 136, 'فارسی': 165, 'عربی': 64, 'زبان انگلیسی': 99,
            'هویت اجتماعی': 90, 'سلامت و بهداشت': 184}

# The MAZ «زودبیست» budget: (stage, exam date, subject, first page, last page).
STAGES = [
    ('۱', '1405-08-25', 'دین و زندگی', 6, 26),
    ('۱', '1405-08-25', 'زبان انگلیسی', 15, 33),
    ('۱', '1405-08-25', 'فارسی', 12, 31),
    ('۱', '1405-08-25', 'عربی', 1, 16),
    ('۳', '1405-09-29', 'فارسی', 32, 59),
    ('۳', '1405-09-29', 'دین و زندگی', 27, 60),
    ('۳', '1405-09-29', 'عربی', 17, 24),
    ('۳', '1405-09-29', 'زبان انگلیسی', 34, 51),
    ('۴', '1405-10-28', 'عربی', 25, 32),
    ('۴', '1405-10-28', 'زبان انگلیسی', 52, 59),
    ('۴', '1405-10-28', 'هویت اجتماعی', 3, 42),
    ('۴', '1405-10-28', 'سلامت و بهداشت', 3, 100),
    ('۴', '1405-10-28', 'فارسی', 60, 83),
    ('۴', '1405-10-28', 'دین و زندگی', 61, 74),
    ('۵', '1405-12-13', 'دین و زندگی', 75, 104),
    ('۵', '1405-12-13', 'عربی', 33, 48),
    ('۵', '1405-12-13', 'زبان انگلیسی', 60, 74),
    ('۵', '1405-12-13', 'فارسی', 84, 110),
    ('۸', '1406-02-29', 'دین و زندگی', 105, 136),
    ('۸', '1406-02-29', 'عربی', 49, 64),
    ('۸', '1406-02-29', 'فارسی', 111, 165),
    ('۸', '1406-02-29', 'زبان انگلیسی', 75, 99),
    ('۸', '1406-02-29', 'هویت اجتماعی', 43, 90),
    ('۸', '1406-02-29', 'سلامت و بهداشت', 101, 184),
]


def segment(book, a, b):
    parts = []
    for lo, hi, title in BOOKS[book]:
        x, y = max(a, lo), min(b, hi)
        if x <= y:
            rng = f'ص{fa(x)}' if x == y else f'ص{fa(x)}–{fa(y)}'
            parts.append(f'{title}؛ {rng}')
    return ' · '.join(parts) or f'ص{fa(a)}–{fa(b)}'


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


def choose(week, prefer_weekday=None, second=False):
    """One empty day per box; a 7 h day may take a second box only if allowed."""
    cand = []
    for di, d in enumerate(week['days']):
        if second:
            if not (len(d['boxes']) == 1 and d['spare'] >= 2):
                continue
        elif d['boxes']:
            continue
        cand.append((di != prefer_weekday, di))
    if not cand:
        return None
    cand.sort()
    return cand[0][1]


def place(week, kind, unit, prefer_weekday=None, second=False):
    di = choose(week, prefer_weekday, second)
    if di is None:
        return None
    d = week['days'][di]
    d['boxes'].append(dict(kind=kind, unit=unit,
                           day=d['name'], date=d['date'], iso=d['iso']))
    return di


TARGET = 7          # pages intended per study box; the deadline overrides it


def chunks_for(pages, target=TARGET):
    return max(1, round(pages / target))


def build():
    """Two passes, no hour filling.

    Pass 1 — how many boxes, and when: the MAZ budget gives every book a
    deadline (its stage exam) and a page count. Each stage is cut into chunks of
    about `TARGET` pages; the chunks of all stages together are spread over the
    plan's weeks by a curve that never falls behind the nearest deadline.

    Pass 2 — where: a chunk studied in week `w` is reviewed in week `w + 1`,
    preferably on the same weekday (exactly 7 days later), otherwise on another
    free day of that same next week (7–13 days later). Never the same week,
    never the same day. One box a day is the base; a second box goes on a
    7-hour day only when the week has no other free day and the deadline needs
    it.
    """
    ids, metas = load()
    weeks = calendar(ids, metas)
    n = len(weeks)
    if not weeks:
        raise SystemExit('no plan weeks')

    # ---- pass 1: the chunk inventory, deadline by deadline
    first_page = {}
    for stage, exam, book, a, b in STAGES:
        first_page[book] = min(first_page.get(book, a), a)
    order = sorted({(exam, book) for stage, exam, book, a, b in STAGES})
    per_stage = defaultdict(list)          # (exam, book) -> chunk sizes
    for stage, exam, book, a, b in sorted(STAGES, key=lambda r: (r[1], PUBLIC.index(r[2]), r[3])):
        pages = b - a + 1
        per_stage[(exam, book)].append(dict(first=a, last=b,
                                            n=chunks_for(pages),
                                            pages=pages))

    # a chunk list per book, in reading order; each chunk carries its deadline
    books = {}
    for book in PUBLIC:
        rows = sorted([(e, r) for (e, bk), v in per_stage.items() if bk == book
                       for r in v], key=lambda x: x[1]['first'])
        seq = []
        for e, r in rows:
            size = -(-r['pages'] // r['n'])          # ceil → even chunk sizes
            p = r['first']
            while p <= r['last']:
                q = min(p + size - 1, r['last'])
                seq.append(dict(book=book, first=p, last=q, exam=e))
                p = q + 1
        books[book] = seq

    total = sum(len(v) for v in books.values())

    def week_deadline(exam):
        """Last week whose days are all strictly before the exam."""
        ok = [t for t, w in enumerate(weeks)
              if all(d['iso'] < exam for d in w['days'])]
        return max(ok) if ok else -1

    # cumulative requirement: all chunks of a stage must be inside deadline week
    deadlines = sorted({c['exam'] for v in books.values() for c in v})
    cum_need = {}
    for ex in deadlines:
        cum_need[ex] = sum(1 for v in books.values() for c in v
                           if c['exam'] and c['exam'] <= ex)

    cursor = {b: 0 for b in PUBLIC}
    assigned = 0
    pending, nxt = [], []
    last_week = n - 1
    for t, w in enumerate(weeks):
        # 1) the reviews promised to this week
        for item in pending:
            di = place(w, 'review', item['unit'], prefer_weekday=item['weekday'])
            if di is None:
                di = place(w, 'review', item['unit'], prefer_weekday=item['weekday'],
                           second=True)
            assert di is not None, f'week {t + 1} ({w["pid"]}): no room for a review'
        pending = []
        if t >= last_week:
            continue

        # 2) how many new chunks this week
        room = len(free_days(w))
        ahead = len(free_days(weeks[t + 1])) if t + 1 < n else 0
        req = 0
        for ex in deadlines:
            if week_deadline(ex) <= t:
                req = max(req, cum_need[ex] - assigned)
        # the study pass has to last until the last MAZ stage (29 Ordibehesht),
        # not finish early: the pages of stage 8 are read in the weeks that lead
        # up to that exam, and only Khordad is left for pure consolidation.
        study_end = max([week_deadline(ex) for ex in deadlines] or [last_week - 1])
        span = max(1, min(study_end, last_week - 1) + 1)
        pace = -(-total // span)
        want = max(req, pace)
        want = min(want, room, ahead)

        for _ in range(want):
            # the most urgent book: fewest weeks left before its own deadline
            best = None
            for book in PUBLIC:
                if cursor[book] >= len(books[book]):
                    continue
                c = books[book][cursor[book]]
                left = week_deadline(c['exam']) - t
                slots = len(books[book]) - cursor[book]
                score = (left, -slots)
                if best is None or score < best[0]:
                    best = (score, book, c)
            if best is None:
                break
            _, book, c = best
            di = place(w, 'study', dict(c))
            if di is None:
                break
            cursor[book] += 1
            assigned += 1
            nxt.append(dict(unit=dict(c), weekday=di))
        pending, nxt = nxt, []

    missing = [(b, len(books[b]) - cursor[b]) for b in PUBLIC if cursor[b] < len(books[b])]
    if missing:
        raise AssertionError(f'unfinished chunks: {missing}')

    # خرداد: the MAZ budget ends by 29 Ordibehesht, but the school exams are in
    # Khordad. The remaining weeks get one more pass over the same pages, one
    # box a day, in book order — consolidation, not new material.
    # only weeks after the last study box get the consolidation pass
    study_weeks = [t for t, w in enumerate(weeks)
                   for d in w['days'] for x in d['boxes'] if x['kind'] == 'study']
    first_free = (max(study_weeks) + 1) if study_weeks else 0
    cyc = sorted([c for b in PUBLIC for c in books[b]],
                 key=lambda c: (PUBLIC.index(c['book']), c['first']))
    for t, w in enumerate(weeks):
        if t < first_free:
            continue
        taken = {(x['unit']['book'], x['unit']['first'], x['unit']['last'])
                 for d in w['days'] for x in d['boxes']}
        for c in list(cyc):
            if not free_days(w):
                break
            key = (c['book'], c['first'], c['last'])
            if key in taken:
                continue
            if place(w, 'extra', dict(c)) is not None:
                taken.add(key)
                cyc.remove(c)
                cyc.append(c)
    n_extra = sum(1 for w in weeks for d in w['days'] for x in d['boxes']
                  if x['kind'] == 'extra')
    return ids, metas, weeks, n_extra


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
    ids, metas, weeks, n_extra = build()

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
                    head = ('مرور ' if review else '') + book
                    d['boxes'].append(dict(
                        subject=TITLE,
                        topic=f'{head}؛ {segment(book, u["first"], u["last"])}',
                        detail=('مرور هفتهٔ بعد' if kind == 'review'
                                else 'جمع‌بندی پیش از امتحان' if kind == 'extra'
                                else 'جمع‌بندی تشریحی؛ متن و تمرین'),
                        hours=1, tests=0, pages=[u['first'], u['last']],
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
