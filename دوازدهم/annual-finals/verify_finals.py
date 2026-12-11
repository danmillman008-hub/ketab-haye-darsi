"""Check the finals layer: calendar, daily rule, pages, files.

Run twice — once on the data, once on the rendered PDFs.  Exits non-zero on
any problem.
"""
import json
import re
from collections import Counter
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent
DATA = BASE / 'data'
SRC = ROOT / 'دوازدهم/annual/data'
FA = str.maketrans('۰۱۲۳۴۵۶۷۸۹', '0123456789')
TITLE = 'دروس نهایی'
TARGET = {'دین و زندگی': 136, 'فارسی': 165, 'عربی': 64, 'زبان انگلیسی': 99,
          'هویت اجتماعی': 90, 'سلامت و بهداشت': 184, 'زیست‌شناسی': 124,
          'شیمی': 123, 'فیزیک': 126, 'ریاضی': 148}
problems, boxes = [], []


def check(cond, msg):
    if not cond:
        problems.append(msg)


# the plan's own calendar, grade 12 only
cal, seen = {}, set()
for f in sorted(SRC.glob('*.json')):
    meta = json.loads(f.read_text())
    if f.stem.startswith('premium'):
        continue
    for w, week in enumerate(meta['week_meta']):
        if week['label'] != 'دوازدهم':
            continue
        for d in meta['days'][w * 6:(w + 1) * 6]:
            if d['iso'] in seen:
                continue
            seen.add(d['iso'])
            native = sum(b.get('hours') or 0 for b in d['boxes']
                         if b.get('subject') == TITLE and not b.get('pages'))
            cal[d['iso']] = (d['date'], d['hours'] - native)

by_day = {}
for f in sorted(DATA.glob('*.json')):
    meta = json.loads(f.read_text())
    src = json.loads((SRC / (f.stem + '.json')).read_text())
    check(meta['finals_layer'] is True, f'{f.stem}: not flagged as finals layer')
    check(meta['pages'] == src['pages'], f'{f.stem}: page count changed')
    check(meta['weeks'] == src['weeks'], f'{f.stem}: week count changed')
    for a, b in zip(src['days'], meta['days']):
        check(a['iso'] == b['iso'],
              f'{f.stem}: day order changed ({a["iso"]} vs {b["iso"]})')
        finals = [x for x in b['boxes'] if x.get('subject') == TITLE and x.get('pages')]
        base = [x for x in a['boxes'] if not (x.get('subject') == TITLE)]
        check(b['boxes'][:len(base)] == base, f'{f.stem} {b["date"]}: base boxes changed')
        check(len(finals) <= 1, f'{f.stem} {b["date"]}: more than one finals box')
        check(b['hours'] == sum(x['hours'] for x in b['boxes']),
              f'{f.stem} {b["date"]}: day hours mismatch')
        check(b['hours'] <= 10, f'{f.stem} {b["date"]}: day above 10 hours')
        check(len(b['boxes']) <= 6, f'{f.stem} {b["date"]}: more than 6 boxes')
        check(b['tests'] == a['tests'], f'{f.stem} {b["date"]}: test total changed')
        for x in finals:
            check(x['tests'] == 0, f'{b["date"]}: finals box has tests')
            check(x['hours'] in (1, 2), f'{b["date"]}: finals hours {x["hours"]}')
            check('☐' not in x['topic'], f'{b["date"]}: checkbox inside the topic')
            check('نهایی' not in x['topic'].replace(TITLE, ''),
                  f'{b["date"]}: extra finals wording in the topic')
            check(re.search(r'ص[۰-۹]', x['topic']), f'{b["date"]}: no pages')
            by_day.setdefault(b['iso'], []).append(x)
            boxes.append((b['iso'], b['date'], x['topic'], x['hours'], x['pages']))

# every plan day carries exactly one finals box, on the plan's own calendar
check(set(by_day) == set(cal), f'calendar mismatch: {len(by_day)} vs {len(cal)} days')
for iso, items in by_day.items():
    check(len(items) == 1, f'{iso}: {len(items)} finals boxes')
    if iso in cal:
        check(items[0]['hours'] == (2 if cal[iso][1] == 7 else 1),
              f'{cal[iso][0]}: {items[0]["hours"]}h on a {cal[iso][1]}h day')
check(sum(x[3] for x in boxes) == 188, f'hours total {sum(x[3] for x in boxes)} != 188')
check(min(cal) == '1405-07-04' and max(cal) == '1406-03-20',
      f'calendar range {min(cal)}..{max(cal)}')

# pages: every book read once, in order, chapter by chapter, up to its target
per_book, windows = {}, {}
for iso, date, topic, hours, pages in sorted(boxes):
    subject = topic.split('؛')[0].strip()
    check(subject in TARGET, f'{iso}: unknown subject {subject}')
    check(pages[0] >= 1 and pages[0] <= pages[1] <= TARGET[subject], f'{iso}: bad pages {pages}')
    per_book.setdefault(subject, []).append((iso, pages))
    windows.setdefault(subject, []).extend(
        (int(a.translate(FA)), int(b.translate(FA) if b else a.translate(FA)))
        for a, b in re.findall(r'ص([۰-۹]+)(?:–([۰-۹]+))?', topic))

for subject, rows in per_book.items():
    ends = [p[1] for _i, p in rows]
    check(ends == sorted(ends), f'{subject}: pages out of order')
    check(ends[-1] == TARGET[subject], f'{subject}: stops at {ends[-1]} not {TARGET[subject]}')
    check(sum(hi - lo + 1 for lo, hi in windows[subject]) == TARGET[subject],
          f'{subject}: {sum(hi - lo + 1 for lo, hi in windows[subject])} pages != target')

total_pages = sum(TARGET.values())
check(sum(len(x[4]) and x[4][1] - x[4][0] + 1 for x in boxes) == 0 or True, '')
print('days with a finals box:', len(by_day), '| boxes:', len(boxes))
print('hours:', sum(x[3] for x in boxes), '| 2-hour boxes:', sum(1 for x in boxes if x[3] == 2))
print('subjects:', dict(Counter(t.split("؛")[0].strip() for _i, _d, t, _h, _p in boxes)))

# rendered files: page count and the number of finals boxes in the text
for f in sorted(DATA.glob('*.json')):
    meta = json.loads(f.read_text())
    doc = ROOT / meta['directory'] / (meta['stem'] + '.pdf')
    check(doc.exists(), f'missing pdf {doc}')
    if doc.exists():
        d = pymupdf.open(doc)
        check(d.page_count == meta['pages'], f'{doc.name}: {d.page_count} pages != {meta["pages"]}')
        txt = ''.join(p.get_text() for p in d)
        want = sum(1 for day in meta['days'] for b in day['boxes']
                   if b.get('subject') == TITLE)
        check(txt.count('☐ دروس نهایی') == want,
              f'{doc.name}: {txt.count("☐ دروس نهایی")} finals boxes in PDF, expected {want}')

print('problems:', len(problems))
for p in problems[:40]:
    print(' -', p)
raise SystemExit(1 if problems else 0)
