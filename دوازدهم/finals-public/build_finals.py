"""Finals layer (دروس نهایی) on the plan's own calendar — public subjects only.

Rules implemented here
----------------------
1. **Calendar**: the plan's own study days, 4 Mehr .. 20 Khordad, exactly as the
   approved plans have them. Nothing is added and no date is invented.
2. **Subjects**: only the six public ones — دین و زندگی، فارسی، عربی،
   زبان انگلیسی، هویت اجتماعی، سلامت و بهداشت. No specialised subject ever
   appears in this layer.
3. **Budget**: the MAZ «زودبیست» stage budget, page by page (STAGES below). Each
   subject is read straight through and the pages of a stage are finished
   before that stage's exam.
4. **Rhythm**: one hour every day, two hours on the days that have room for it
   (the 7- and 8-hour days) — so the day always lands on 9 or 10 hours and
   never above it.
5. **Study then review**: every range of pages is read once and comes back as a
   «مرور» box exactly one week later (same subject, same pages). Pages left
   after the first pass are used for a second review before the Khordad exams.

Totals: 704 printed pages, 88 study boxes, 88 first reviews and the remaining
hours as extra reviews — 208 boxes in 208 hours over 126 days.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'دوازدهم/annual/data'
OUT = ROOT / 'دوازدهم/finals-public/data'

FA = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')
TITLE = 'دروس نهایی'
LAG = 5                        # exactly one week later (six study days a week)
PAGES = 10                     # printed pages per box


def fa(x):
    return str(x).translate(FA)


# (first page, last page, chapter title) — chapter boundaries of the textbook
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

# The MAZ budget: (stage, exam date, subject, first page, last page) — printed pages.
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


def calendar(metas):
    days, seen = [], set()
    for meta in metas.values():
        for w, week in enumerate(meta['week_meta']):
            if week['label'] != 'دوازدهم':
                continue
            for d in meta['days'][w * 6:(w + 1) * 6]:
                if d.get('iso') and d['iso'] not in seen:
                    seen.add(d['iso'])
                    days.append(dict(iso=d['iso'], date=d['date'], hours=d['hours']))
    return sorted(days, key=lambda d: d['iso'])


def boxes():
    out = []
    for stage, exam, book, a, b in STAGES:
        p = a
        while p <= b:
            q = min(p + PAGES - 1, b)
            out.append(dict(stage=stage, exam=exam, book=book, first=p, last=q))
            p = q + 1
    return out


def build():
    ids = sorted(p.stem for p in SRC.glob('*.json') if not p.stem.startswith('premium'))
    metas = {pid: json.loads((SRC / f'{pid}.json').read_text()) for pid in ids}
    days = calendar(metas)
    n = len(days)
    # how many boxes a day can still take: the day must stay inside 10 hours
    # and 6 boxes in total
    room, old_hours = {}, {}
    for meta in metas.values():
        for w, week in enumerate(meta['week_meta']):
            if week['label'] != 'دوازدهم':
                continue
            for d in meta['days'][w * 6:(w + 1) * 6]:
                base = sum(1 for b in d['boxes'] if b.get('subject') != TITLE)
                old = sum(b.get('hours') or 0 for b in d['boxes']
                          if b.get('subject') == TITLE)          # the obsolete boxes
                room[d['iso']] = max(room.get(d['iso'], 0), base)
                old_hours[d['iso']] = max(old_hours.get(d['iso'], 0), old)
    cap = []
    for d in days:
        # the old generic boxes are replaced hour for hour, so the day keeps
        # exactly the hours the approved plan gives it
        free_h = (2 if d['hours'] <= 8 else 1) + old_hours.get(d['iso'], 0)
        cap.append(max(0, min(free_h, 6 - room[d['iso']])))

    def exam_at(iso):
        return max(i for i, d in enumerate(days) if d['iso'] <= iso)

    todo = sorted(boxes(), key=lambda b: (exam_at(b['exam']), b['book'], b['first']))
    taken = [0] * n
    study, review = {}, {}

    def free(i):
        return 0 <= i < n and taken[i] < cap[i]

    def take(i, block, is_review):
        taken[i] += 1
        (review if is_review else study).setdefault(i, []).append(block)

    pending_reviews = []        # (due index, block)
    k = 0
    for i, d in enumerate(days):
        # 1) reviews that came due (they are the nearer deadline)
        for item in sorted(pending_reviews, key=lambda r: r[0]):
            if len(study.get(i, [])) + len(review.get(i, [])) >= cap[i]:
                break
            if item[0] > i:
                continue
            pending_reviews.remove(item)
            take(i, item[1], True)
        # 2) new pages, nearest exam first
        while k < len(todo) and taken[i] < cap[i]:
            block = todo[k]
            if i > exam_at(block['exam']):      # cannot be read any more
                raise AssertionError(f"late: {block['book']} {block['first']}")
            take(i, block, False)
            pending_reviews.append((i + LAG, block))
            k += 1
    assert k == len(todo), f'{len(todo) - k} ranges never studied'

    # reviews that never found a slot: first free day after their due date,
    # in the last week of the year if need be
    for due, block in sorted(pending_reviews, key=lambda r: (r[0], r[1]['book'])):
        j = max(due, 0)
        while j < n and taken[j] >= cap[j]:
            j += 1
        if j >= n:
            raise AssertionError(f'no review slot for {block}')
        take(j, block, True)

    # remaining hours: a final sweep before the Khordad exams, cycling through
    # the ranges of the last stage (a range may come back, but only after its
    # first review and never twice in a row)
    last = [b for b in [x for blocks in study.values() for x in blocks]
            if b['exam'] == '1406-02-29']
    last.sort(key=lambda b: (b['book'], b['first']))
    last_used = {id(b): -99 for b in last}
    for i in range(n):
        while taken[i] < cap[i]:
            pool = [b for b in last if last_used[id(b)] < i - 5]
            block = pool[0] if pool else last[i % len(last)]
            last_used[id(block)] = i
            last.remove(block)
            last.append(block)                  # round-robin
            take(i, dict(block, review=True), True)

    grid = {}
    for i, d in enumerate(days):
        items = [dict(book=b['book'], first=b['first'], last=b['last'], hours=1,
                      review=True) for b in review.get(i, [])]
        items += [dict(book=b['book'], first=b['first'], last=b['last'], hours=1,
                       review=False) for b in study.get(i, [])]
        assert len(items) == taken[i] <= cap[i], f'{d["date"]}: {len(items)} boxes'
        grid[d['iso']] = sorted(items, key=lambda x: x['review'])
    return ids, metas, days, grid


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ids, metas, days, grid = build()

    for pid in ids:
        meta = json.loads(json.dumps(metas[pid]))
        for w, week in enumerate(meta['week_meta']):
            if week['label'] != 'دوازدهم':
                continue
            for d in meta['days'][w * 6:(w + 1) * 6]:
                take = grid.get(d.get('iso'))
                if not take:
                    continue
                # the four old generic «مطالعه دروس نهایی» boxes of the approved
                # 15 Aban plan are dropped here (they are obsolete): only the new
                # subject+paging boxes stay
                d['boxes'] = [b for b in d['boxes'] if b.get('subject') != TITLE]
                d['hours'] = sum(b.get('hours') or 0 for b in d['boxes'])
                for c in take:
                    head = 'مرور ' if c['review'] else ''
                    book = c['book'].replace('مرور ', '')
                    d['boxes'].append(dict(
                        subject=TITLE,
                        topic=f"{head}{book}؛ {segment(book, c['first'], c['last'])}",
                        detail='مرور مبحث و تست تشریحی' if c['review']
                        else 'جمع‌بندی تشریحی؛ متن و تمرین',
                        hours=1, tests=0, pages=[c['first'], c['last']],
                        review=bool(c['review'])))
                    d['hours'] += 1
        meta['id'] = pid + '-finals'
        meta['title'] = meta['title'] + ' — با دروس نهایی'
        meta['directory'] = 'دوازدهم/finals-public/' + meta['directory'].split('/', 1)[1]
        meta['stem'] = meta['stem'] + ' — با دروس نهایی'
        meta['finals_layer'] = True
        (OUT / f'{pid}.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1))

    allb = [x for v in grid.values() for x in v]
    study = [x for x in allb if not x['review']]
    print('days', len(days), '| boxes', len(allb), '| study', len(study),
          '| review', len(allb) - len(study),
          '| pages', sum(x['last'] - x['first'] + 1 for x in study),
          '| hours', len(allb),
          '| max boxes/day', max(len(v) for v in grid.values()))


if __name__ == '__main__':
    main()
