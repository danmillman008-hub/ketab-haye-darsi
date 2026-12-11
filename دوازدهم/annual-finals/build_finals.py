"""Finals layer (دروس نهایی) for the grade-12 plans.

Rule: **one 1-hour finals box on every study day, and a 2-hour box on the
7-hour days.** The layer runs on the plan's own calendar — from its first day
(۴ مهر) to its last (۲۰ خرداد) — with no new dates, no stage names and no
source names.

Budget: the finals budget of the ten subjects, read once, in order; each box
cites subject + chapter + printed pages + hours.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'دوازدهم/annual/data'
OUT = ROOT / 'دوازدهم/annual-finals/data'

FA = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')
TITLE = 'دروس نهایی'
SHORT_DAY = 7                  # a 7-hour day takes a 2-hour finals box


def fa(x):
    return str(x).translate(FA)


# (first page, last page, chapter title) — chapter boundaries of the textbook
BOOKS = {
    'زیست‌شناسی': [(1, 20, 'فصل ۱: مولکول‌های اطلاعاتی'), (21, 36, 'فصل ۲: جریان اطلاعات'),
                   (37, 46, 'فصل ۳: انتقال اطلاعات'), (47, 62, 'فصل ۴: تغییر اطلاعات وراثتی'),
                   (63, 76, 'فصل ۵: از ماده به انرژی'), (77, 90, 'فصل ۶: از انرژی به ماده'),
                   (91, 106, 'فصل ۷: فناوری‌های نوین'), (107, 124, 'فصل ۸: رفتار جانوران')],
    'شیمی': [(1, 36, 'فصل ۱: مولکول‌ها در خدمت تندرستی'), (37, 66, 'فصل ۲: آسایش و رفاه'),
             (67, 90, 'فصل ۳: هنر، زیبایی و ماندگاری'),
             (91, 123, 'فصل ۴: راهی به آیندهٔ روشن‌تر')],
    'فیزیک': [(1, 26, 'فصل ۱: حرکت بر خط راست'), (27, 52, 'فصل ۲: دینامیک'),
              (53, 94, 'فصل ۳: نوسان و امواج'), (95, 126, 'فصل ۴: اتمی و هسته‌ای')],
    'ریاضی': [(1, 30, 'فصل ۱: تابع'), (31, 48, 'فصل ۲: مثلثات'), (49, 64, 'فصل ۳: حد'),
              (65, 100, 'فصل ۴: مشتق'), (101, 120, 'فصل ۵: کاربرد مشتق'),
              (121, 142, 'فصل ۶: هندسه'), (143, 148, 'فصل ۷: احتمال')],
    'دین و زندگی': [(1, 26, 'درس ۱–۲'), (27, 60, 'درس ۳–۵'), (61, 104, 'درس ۶–۸'),
                    (105, 136, 'درس ۹–۱۰')],
    'فارسی': [(1, 59, 'درس ۱–۵'), (60, 110, 'درس ۶–۱۰'), (111, 140, 'درس ۱۱–۱۳'),
              (141, 165, 'درس ۱۴–۱۸')],
    'عربی': [(1, 32, 'درس ۱–۲'), (33, 48, 'درس ۳'), (49, 64, 'درس ۴')],
    'زبان انگلیسی': [(1, 59, 'درس ۱–۲'), (60, 74, 'درس ۳'), (75, 99, 'درس ۴')],
    'هویت اجتماعی': [(1, 44, 'درس ۱–۵'), (45, 90, 'درس ۶–۱۰')],
    'سلامت و بهداشت': [(1, 100, 'درس ۱–۸'), (101, 184, 'درس ۹–۱۴')],
}

# last printed page of each subject in the finals budget
TARGET = {'دین و زندگی': 136, 'فارسی': 165, 'عربی': 64, 'زبان انگلیسی': 99,
          'هویت اجتماعی': 90, 'سلامت و بهداشت': 184, 'زیست‌شناسی': 124,
          'شیمی': 123, 'فیزیک': 126, 'ریاضی': 148}


def chapters(book, limit):
    out = []
    for lo, hi, title in BOOKS[book]:
        lo, hi = max(lo, 1), min(hi, limit)
        if lo <= hi:
            out.append((lo, hi, title))
    return out


def segment(book, a, b):
    parts = []
    for lo, hi, title in chapters(book, b):
        x, y = max(a, lo), min(b, hi)
        if x <= y:
            rng = f'ص{fa(x)}' if x == y else f'ص{fa(x)}–{fa(y)}'
            parts.append(f'{title}؛ {rng}')
    return ' · '.join(parts)


def whole_weeks(meta):
    """The grade-12 days of a plan, in order (the other grades are ignored)."""
    for w, week in enumerate(meta['week_meta']):
        if week['label'] == 'دوازدهم':
            yield from meta['days'][w * 6:(w + 1) * 6]


def calendar(metas, ids):
    days, seen = [], set()
    for pid in ids:
        for d in whole_weeks(metas[pid]):
            if d.get('iso') and d['iso'] not in seen:
                seen.add(d['iso'])
                days.append(dict(iso=d['iso'], date=d['date'], hours=d['hours'],
                                 native=sum(b.get('hours') or 0 for b in d['boxes']
                                            if b.get('subject') == TITLE and not b.get('pages'))))
    days.sort(key=lambda d: d['iso'])
    # a day's own load, without the generic finals box the plan already has
    for d in days:
        d['load'] = d['hours'] - d['native']
    return days


def sizes(days, total_hours):
    """Boxes per book: a 2-hour one for every 7-hour day, 1-hour ones elsewhere."""
    n2 = sum(1 for d in days if d['load'] == SHORT_DAY)
    plan = {}
    for book, pages in TARGET.items():
        h = max(1, round(pages * total_hours / sum(TARGET.values())))
        plan[book] = [min(h // 2, round(h * n2 / total_hours)), h]
    while sum(v[0] for v in plan.values()) > n2:            # too many 2-hour boxes
        b = max(plan, key=lambda k: plan[k][0])
        plan[b][0] -= 1
    while sum(v[0] for v in plan.values()) < n2:            # too few
        b = min((k for k in plan if 2 * (plan[k][0] + 1) <= plan[k][1]),
                key=lambda k: plan[k][0] / plan[k][1])
        plan[b][0] += 1
    out = {}
    for book, (two, h) in plan.items():
        out[book] = [2] * two + [1] * (h - 2 * two)
        out[book].sort(key=lambda s: -s)                    # big boxes first
    assert sum(sum(v) for v in out.values()) == total_hours, sum(sum(v) for v in out.values())
    assert all(sum(1 for x in v if x == 2) == plan[b][0] for b, v in out.items())
    return out


def boxes(book, sizes_list):
    """Split the book's pages over its boxes, keeping chapter boundaries."""
    limit = TARGET[book]
    total = sum(sizes_list)
    chunks, cursor = [], 1
    for n, size in enumerate(sizes_list):
        want = round(limit * sum(sizes_list[:n + 1]) / total) - (cursor - 1)
        want = max(want, 1)
        end = min(cursor + want - 1, limit)
        if n == len(sizes_list) - 1:
            end = limit
        chunks.append((cursor, end, size))
        cursor = end + 1
    assert cursor == limit + 1, (book, cursor, limit)
    return chunks


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ids = sorted(p.stem for p in SRC.glob('*.json') if not p.stem.startswith('premium'))
    metas = {pid: json.loads((SRC / f'{pid}.json').read_text()) for pid in ids}

    days = calendar(metas, ids)
    quota = {d['iso']: (2 if d['load'] == SHORT_DAY else 1) for d in days}
    total_hours = sum(quota.values())
    assert all(d['load'] + quota[d['iso']] <= 10 for d in days)

    plan = sizes(days, total_hours)
    left = {b: {2: sum(1 for x in plan[b] if x == 2),
                1: sum(1 for x in plan[b] if x == 1)} for b in TARGET}
    total_boxes = {b: len(plan[b]) for b in TARGET}

    # day by day: the book that is furthest behind takes the day,
    # and the box is the size the day needs
    order = []
    for d in days:
        size = quota[d['iso']]
        live = [b for b in TARGET if left[b][size]]
        assert live, f'no {size}-hour box left for {d["iso"]}'
        book = min(live, key=lambda b: (total_boxes[b] - sum(left[b].values())) / total_boxes[b])
        left[book][size] -= 1
        order.append((d, book, size))
    assert all(sum(v.values()) == 0 for v in left.values()), left

    # pages: each book is read straight through, in the order its boxes fall
    book_hours = {b: sum(plan[b]) for b in TARGET}
    cursor, seen_hours, schedule = {b: 1 for b in TARGET}, {b: 0 for b in TARGET}, {}
    for d, book, size in order:
        seen_hours[book] += size
        first = cursor[book]
        if seen_hours[book] == book_hours[book]:
            last = TARGET[book]                     # the book ends exactly on target
        else:
            last = max(first, round(TARGET[book] * seen_hours[book] / book_hours[book]))
        cursor[book] = last + 1
        schedule[d['iso']] = [dict(book=book, first=first, last=last, hours=size)]
    assert all(cursor[b] == TARGET[b] + 1 for b in TARGET), cursor

    for pid in ids:
        meta = json.loads(json.dumps(metas[pid]))
        for d in whole_weeks(meta):
            take = schedule.get(d.get('iso'))
            if not take:
                continue
            d['boxes'] = [b for b in d['boxes'] if b.get('subject') != TITLE]
            d['hours'] = sum(b.get('hours') or 0 for b in d['boxes'])
            # d['tests'] is left exactly as the approved plan has it
            for c in take:
                d['boxes'].append(dict(
                    subject=TITLE,
                    topic=f"{c['book']}؛ {segment(c['book'], c['first'], c['last'])}",
                    detail='جمع‌بندی تشریحی؛ متن و تمرین',
                    hours=c['hours'], tests=0, pages=[c['first'], c['last']]))
                d['hours'] += c['hours']
        meta['id'] = pid + '-finals'
        meta['title'] = meta['title'] + ' — با دروس نهایی'
        meta['directory'] = ('دوازدهم/annual-finals/' + meta['directory'].split('/', 1)[1])
        meta['stem'] = meta['stem'] + ' — با دروس نهایی'
        meta['finals_layer'] = True
        (OUT / f'{pid}.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1))

    longest = max((len(c['topic']), c['topic']) for day in schedule.values() for c in
                  [dict(topic=f"{x['book']}؛ {segment(x['book'], x['first'], x['last'])}")
                   for x in day])
    print(f"days {len(days)} | boxes {sum(len(v) for v in schedule.values())} | "
          f"hours {total_hours} | two-hour days {quota and sum(1 for d in days if quota[d['iso']] == 2)} | "
          f"max day {max(d['load'] + quota[d['iso']] for d in days)} | "
          f"first {days[0]['iso']} | last {days[-1]['iso']} | longest topic {longest[0]}")


if __name__ == '__main__':
    main()
