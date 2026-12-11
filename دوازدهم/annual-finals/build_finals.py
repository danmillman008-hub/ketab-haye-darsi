"""Build the experimental 'finals' (زودبیست) layer on top of the approved grade-12 plans.

Nothing outside `دوازدهم/annual-finals/data/` is written by this script.
Formula (approved by the user):
  * one 1-hour public-finals box on EVERY grade-12 study day, from 4 Mehr to 30 Ordibehesht;
  * 12 printed pages per hour => 12 pages per box;
  * nearest-deadline ordering (the MAZ zaudbist exam that comes first);
  * the box is an extra slot in the day; the day's hours/tests are re-totalled.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'دوازدهم/annual/data'
OUT = ROOT / 'دوازدهم/annual-finals/data'

FA_DIGITS = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')
RATE = 12            # printed pages per hour
BOX_TITLE = 'دروس نهایی'
BOX_HOURS = 1
BOX_DETAIL = 'مطالعهٔ اول + حاشیه‌نویسی؛ تمرین تشریحی'
START = '1405-07-04'  # ۴ مهر ۱۴۰۵ — first day of the existing plan
END = '1406-02-30'    # ۳۰ اردیبهشت ۱۴۰۶

# ---------------------------------------------------------------- books
# page -> chapter/goftar titles.  Only chapter-level titles are used in the
# student file; no source name and no page-catalog wording leaks into it.
BOOKS = {
    'دین۳': [
        (6, 26, 1, 'درس ۱: هستی‌بخش'), (27, 42, 2, 'درس ۲: یگانهٔ بی‌همتا'),
        (43, 60, 3, 'درس ۳: توحید و سبک زندگی'), (61, 74, 4, 'درس ۴: فقط برای او'),
        (75, 79, 5, 'درس ۵: قدرت پرواز'), (80, 90, 6, 'درس ۶: سنت‌های خداوند'),
        (91, 104, 7, 'درس ۷: در مسیر حق'), (105, 118, 8, 'درس ۸: دیگری را نابود نکن'),
        (119, 136, 9, 'درس ۹: پایه‌های زندگی'),
    ],
    'فارسی۳': [
        (12, 31, 1, 'درس ۱–۳: ادبیات تعلیمی و پایداری'),
        (32, 45, 4, 'درس ۴: ادبیات سفر و زندگی'),
        (46, 59, 5, 'درس ۵: ادبیات انقلاب'),
        (60, 72, 6, 'درس ۶–۷: ادبیات بومی و حماسی'),
        (73, 85, 8, 'درس ۸: ادبیات جهان'),
        (86, 97, 9, 'درس ۹: ادبیات معاصر'),
        (98, 110, 10, 'درس ۱۰: ادبیات غنایی'),
        (111, 124, 11, 'درس ۱۱: ادبیات نمایشی'),
        (125, 140, 12, 'درس ۱۲: ادبیات داستانی'),
        (141, 152, 13, 'درس ۱۳: ادبیات تطبیقی'),
        (153, 165, 14, 'درس ۱۴: ادبیات پژوهش'),
    ],
    'عربی۳': [
        (1, 16, 1, 'درس ۱: متن و تمرین'),
        (17, 32, 2, 'درس ۲: متن و تمرین'),
        (33, 48, 3, 'درس ۳: متن و تمرین'),
        (49, 64, 4, 'درس ۴: متن و تمرین'),
    ],
    'زبان۳': [
        (15, 33, 1, 'درس ۱: Reading و واژگان'),
        (34, 51, 2, 'درس ۲: Reading و واژگان'),
        (52, 59, 3, 'درس ۳: Reading'),
        (60, 74, 4, 'درس ۴: Reading و Conversation'),
        (75, 86, 5, 'درس ۵: Reading و Writing'),
        (87, 99, 6, 'درس ۶: Reading و مرور'),
    ],
    'هویت': [
        (2, 12, 1, 'درس ۱: هویت فردی'),
        (13, 24, 2, 'درس ۲: هویت اجتماعی'),
        (25, 34, 3, 'درس ۳: هویت و رسانه'),
        (35, 44, 4, 'درس ۴: هویت و فناوری'),
        (45, 56, 5, 'درس ۵: هویت و فرهنگ'),
        (57, 68, 6, 'درس ۶: هویت و خانواده'),
        (69, 78, 7, 'درس ۷: هویت و جامعه'),
        (79, 90, 8, 'درس ۸: جمع‌بندی'),
    ],
    'سلامت': [
        (3, 16, 1, 'درس ۱: سلامت و بهداشت'), (17, 30, 2, 'درس ۲: تغذیه'),
        (31, 44, 3, 'درس ۳: فعالیت بدنی'), (45, 58, 4, 'درس ۴: بهداشت محیط'),
        (59, 72, 5, 'درس ۵: بهداشت فردی'), (73, 86, 6, 'درس ۶: سلامت روان'),
        (87, 100, 7, 'درس ۷: آسیب‌های اجتماعی'), (101, 116, 8, 'درس ۸: بیماری‌ها'),
        (117, 130, 9, 'درس ۹: پیشگیری'), (131, 144, 10, 'درس ۱۰: بهداشت باروری'),
        (145, 158, 11, 'درس ۱۱: سلامت و رسانه'), (159, 172, 12, 'درس ۱۲: سلامت و جامعه'),
        (173, 184, 13, 'درس ۱۳: جمع‌بندی'),
    ],
}

# ---------------------------------------------------------------- MAZ zaudbist public rows
# (stage, subject, cumulative printed page target, exam ISO date)
# Cumulative targets are the endpoints printed in the zaudbist programme.
STAGES = [
    dict(stage=1, name='مرحله ۱ — آبان', rows=[
        ('دین۳', 26, '1405-08-19'), ('زبان۳', 33, '1405-08-21'),
        ('فارسی۳', 31, '1405-08-23'), ('عربی۳', 16, '1405-08-25')]),
    dict(stage=3, name='مرحله ۳ — آذر', rows=[
        ('فارسی۳', 59, '1405-09-19'), ('دین۳', 60, '1405-09-22'),
        ('عربی۳', 24, '1405-09-24'), ('زبان۳', 51, '1405-09-29')]),
    dict(stage=4, name='مرحله ۴ — دی', rows=[
        ('عربی۳', 32, '1405-10-14'), ('زبان۳', 59, '1405-10-19'),
        ('هویت', 42, '1405-10-21'), ('سلامت', 100, '1405-10-24'),
        ('فارسی۳', 83, '1405-10-26'), ('دین۳', 74, '1405-10-28')]),
    dict(stage=5, name='مرحله ۵ — اسفند', rows=[
        ('دین۳', 104, '1405-12-05'), ('عربی۳', 48, '1405-12-09'),
        ('زبان۳', 74, '1405-12-11'), ('فارسی۳', 110, '1405-12-13')]),
    dict(stage=8, name='مرحله ۸ — اردیبهشت', rows=[
        ('دین۳', 136, '1406-02-15'), ('عربی۳', 64, '1406-02-18'),
        ('فارسی۳', 165, '1406-02-21'), ('زبان۳', 99, '1406-02-25'),
        ('هویت', 90, '1406-02-27'), ('سلامت', 184, '1406-02-29')]),
]

# The book starts at these pages; everything before them is front matter.
FIRST = {'دین۳': 6, 'زبان۳': 15, 'فارسی۳': 12, 'عربی۳': 1, 'هویت': 2, 'سلامت': 3}


def fa(x):
    return str(x).translate(FA_DIGITS)


def segment(book, a, b):
    """Readable description of printed pages a..b of one book (b inclusive).

    Every touched chapter is printed with its own explicit page range, so the
    student always sees exact pages even when a box covers a whole chapter.
    """
    parts = []
    for s, e, _unit, title in BOOKS[book]:
        lo, hi = max(a, s), min(b, e)
        if lo <= hi:
            rng = f'ص{fa(lo)}' if lo == hi else f'ص{fa(lo)}–{fa(hi)}'
            parts.append(f'{title}؛ {rng}')
    return ' · '.join(parts) if parts else f'ص{fa(a)}–{fa(b)}'


def checkpoints():
    """Per-subject exam checkpoints with the fresh pages each one adds."""
    out, prev = [], {}
    for st in STAGES:
        for book, target, iso in st['rows']:
            first = prev.get(book, FIRST[book] - 1) + 1
            prev[book] = target
            out.append(dict(book=book, first=first, last=target, iso=iso,
                            stage=st['name'], n=target - first + 1))
    return out


def build_schedule(days):
    """Spread each stage's fresh pages evenly over the days after the previous stage.

    Within a stage the boxes are handed out in deadline order (nearest exam
    first), so every page is read before the exam that asks for it.  Inside a
    single subject the page windows are contiguous and ascending.
    """
    days = sorted({d['iso']: d for d in days if START <= d['iso'] <= END}.values(),
                  key=lambda d: d['iso'])
    schedule, used = {}, set()
    prev_end = START
    prev_target = {}          # cumulative page target reached in earlier stages
    for st in STAGES:
        last_exam = max(iso for _b, _t, iso in st['rows'])
        cps = []
        for book, target, iso in st['rows']:
            start_page = prev_target.get(book, FIRST[book] - 1) + 1
            cps.append(dict(book=book, first=start_page, last=target, iso=iso,
                            stage=st['name'], n=target - start_page + 1))
            prev_target[book] = target
        total = sum(math.ceil(cp['n'] / RATE) for cp in cps)
        pool = [d for d in days if prev_end <= d['iso'] < last_exam and d['iso'] not in used]
        assert len(pool) >= total, f"{st['name']}: {len(pool)} days < {total} boxes"
        step = len(pool) / total
        picked = sorted({d['iso']: d for d in
                         (pool[min(len(pool) - 1, int(i * step))] for i in range(total))}.values(),
                        key=lambda d: d['iso'])
        assert len(picked) == total, f"{st['name']}: picked {len(picked)} != {total}"
        queue = []
        for cp in sorted(cps, key=lambda c: (c['iso'], c['book'])):
            queue += [cp] * math.ceil(cp['n'] / RATE)
        cursor = {cp['book']: cp['first'] for cp in cps}
        totals = {cp['book']: cp['last'] for cp in cps}
        for d, cp in zip(picked, queue):
            first = cursor[cp['book']]
            last = min(first + RATE - 1, cp['last'], totals[cp['book']])
            cursor[cp['book']] = last + 1
            assert d['iso'] < cp['iso'], f"{st['name']}: {cp['book']} box after its exam"
            schedule[d['iso']] = dict(book=cp['book'], first=first, last=last,
                                      iso=cp['iso'], stage=cp['stage'],
                                      n=last - first + 1, date=d['date'])
            used.add(d['iso'])
        for book in totals:
            assert cursor[book] == totals[book] + 1, f"page leak {book} in {st['name']}"
        for cp in cps:
            pass
        prev_end = last_exam
    return schedule


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ids = sorted(p.stem for p in SRC.glob('*.json'))
    # Gather every grade-12 day once, in chronological order, to plan globally.
    alldays = []
    for pid in ids:
        meta = json.loads((SRC / f'{pid}.json').read_text())
        for d in meta['days']:
            if d.get('iso'):
                alldays.append(dict(iso=d['iso'], name=d['name'], date=d['date']))
    alldays.sort(key=lambda d: d['iso'])
    schedule = build_schedule(alldays)

    summary = []
    for pid in ids:
        meta = json.loads((SRC / f'{pid}.json').read_text())
        meta = json.loads(json.dumps(meta))  # deep copy
        added = 0
        for d in meta['days']:
            d['boxes'] = [b for b in d['boxes'] if b.get('subject') != BOX_TITLE]
            d['hours'] = sum(b.get('hours') or 0 for b in d['boxes'])
            d['tests'] = sum(b.get('tests') or 0 for b in d['boxes'])
            sched = schedule.get(d.get('iso') or '')
            if not sched:
                continue
            box = dict(subject=BOX_TITLE,
                       topic=f"{sched['book']}؛ {segment(sched['book'], sched['first'], sched['last'])}",
                       detail=BOX_DETAIL, hours=BOX_HOURS, tests=0,
                       stage=sched['stage'], fixture=True)
            d['boxes'].append(box)
            d['hours'] = sum(b.get('hours') or 0 for b in d['boxes'])
            added += 1
        meta['id'] = pid + '-finals'
        meta['title'] = meta['title'] + ' — با دروس نهایی'
        meta['directory'] = 'دوازدهم/annual-finals/' + meta['directory'].split('/', 1)[1]
        meta['stem'] = meta['stem'] + ' — با دروس نهایی'
        meta['finals_layer'] = True
        (OUT / f'{pid}.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1))
        summary.append((pid, added))

    report = []
    for pid, added in summary:
        if added:
            report.append(f'{pid}: +{added} box')
    (OUT / 'SCHEDULE.md').write_text(render_report(schedule), encoding='utf-8')
    print('\n'.join(report))
    print('days with a finals box:', len(schedule))


def render_report(schedule):
    lines = ['# لایهٔ آزمایشی دروس نهایی (زودبیست)', '',
             'هر روز مطالعهٔ دوازدهم یک باکس ۱ ساعتهٔ «دروس نهایی» می‌گیرد؛ ۱۲ صفحه در هر باکس.',
             'ترتیب: نزدیک‌ترین آزمون عمومی ماز.', '',
             '| تاریخ | درس | صفحه | آزمون |', '|---|---|---|---|']
    for iso in sorted(schedule):
        s = schedule[iso]
        lines.append(f"| {s['date']} | {s['book']} | {fa(s['first'])}–{fa(s['last'])} | {s['stage']} |")
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    main()
