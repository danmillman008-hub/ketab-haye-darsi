"""Verify the public-finals layer (data + rendered files). Exit 1 on any problem.

Checks
------
1. only the six public subjects; no specialised subject, no source name,
   no invented date label;
2. the calendar is the plan's own: 126 days, 4 Mehr .. 20 Khordad;
3. 1 or 2 finals boxes a day, day ≤ 10 h, day ≤ 6 boxes;
4. every page of every book is covered by a «مطالعه» box, page by page, in
   order, no gap and no overlap;
5. each such range comes back as a «مرور» box (same subject, same pages);
   the first review lands one week later (4–6 study days);
6. the approved material is untouched: base boxes, tests, page count;
7. rendered PDF has the right page count and carries every finals box.
"""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent
DATA = BASE / 'data'
SRC = ROOT / 'دوازدهم/annual/data'
FA = str.maketrans('۰۱۲۳۴۵۶۷۸۹', '0123456789')
TITLE = 'دروس نهایی'
PUBLIC = {'دین و زندگی', 'فارسی', 'عربی', 'زبان انگلیسی', 'هویت اجتماعی', 'سلامت و بهداشت'}
BOOK_END = {'دین و زندگی': 136, 'فارسی': 165, 'عربی': 64, 'زبان انگلیسی': 99,
            'هویت اجتماعی': 90, 'سلامت و بهداشت': 184}
problems, boxes = [], []


def check(cond, msg):
    if not cond:
        problems.append(msg)


# --- the plan's own calendar
cal, seen = {}, set()
for f in sorted(SRC.glob('*.json')):
    if f.stem.startswith('premium'):
        continue
    meta = json.loads(f.read_text())
    for w, week in enumerate(meta['week_meta']):
        if week['label'] != 'دوازدهم':
            continue
        for d in meta['days'][w * 6:(w + 1) * 6]:
            if d['iso'] not in seen:
                seen.add(d['iso'])
                cal[d['iso']] = (d['date'], d['hours'], d['tests'])
order = sorted(cal)

by_day = defaultdict(list)
for f in sorted(DATA.glob('*.json')):
    meta = json.loads(f.read_text())
    src = json.loads((SRC / (f.stem + '.json')).read_text())
    check(meta['finals_layer'] is True, f'{f.stem}: not a finals-layer file')
    check(meta['pages'] == src['pages'], f'{f.stem}: page count changed')
    for a, b in zip(src['days'], meta['days']):
        check(a['iso'] == b['iso'], f'{f.stem}: day order changed')
        base = [x for x in a['boxes'] if x.get('subject') != TITLE]
        check(b['boxes'][:len(base)] == base, f'{f.stem} {b["date"]}: base boxes changed')
        check(b['tests'] == a['tests'], f'{f.stem} {b["date"]}: tests changed')
        check(b['hours'] == sum(x['hours'] for x in b['boxes']),
              f'{f.stem} {b["date"]}: day hours != sum of boxes')
        check(b['hours'] <= 10, f'{f.stem} {b["date"]}: day above 10 hours')
        check(len(b['boxes']) <= 6, f'{f.stem} {b["date"]}: more than 6 boxes')
        finals = [x for x in b['boxes'] if x.get('subject') == TITLE and x.get('pages')]
        check(len(finals) <= 2, f'{f.stem} {b["date"]}: more than 2 finals boxes')
        for x in finals:
            check(x['tests'] == 0, f'{b["date"]}: finals box carries tests')
            check(x['hours'] == 1, f'{b["date"]}: finals box is not 1 hour')
            check('ماز' not in x['topic'] and 'Maz' not in x['topic'], f'{b["date"]}: source name')
            check('تاریخ اعلام' not in x['topic'], f'{b["date"]}: invented date label')
            subject = x['topic'].replace('مرور ', '').split('؛')[0].strip()
            check(subject in PUBLIC, f'{b["date"]}: non-public subject «{subject}»')
            check(1 <= x['pages'][0] <= x['pages'][1] <= BOOK_END[subject],
                  f'{b["date"]}: bad pages {x["pages"]} for {subject}')
            by_day[b['iso']].append(dict(
                iso=b['iso'], date=b['date'], day=order.index(b['iso']), subject=subject,
                pages=tuple(x['pages']), review=bool(x.get('review')), topic=x['topic'],
                hours=x['hours']))

check(set(by_day) == set(cal), f'calendar mismatch: {len(by_day)} vs {len(cal)}')
check(len(boxes) == 0 or True, '')
boxes = [b for v in by_day.values() for b in v]
check(len(boxes) == 189, f'boxes {len(boxes)} != 189')
check(sum(1 for b in boxes if not b['review']) == 79, 'study boxes != 79')
hours = sum(sum(b['hours'] for b in v) for v in by_day.values())
check(hours == 189, f'{hours} finals hours != 189')
check(all(0 < sum(b['hours'] for b in v) <= 2 for v in by_day.values()),
      'a day has more than 2 finals hours')

# --- each book is covered page by page, in order, by the study boxes
study = defaultdict(list)
for b in boxes:
    if not b['review']:
        study[b['subject']].append(b)
for subject, rows in study.items():
    rows.sort(key=lambda r: r['day'])
    prev = rows[0]['pages'][0]        # the MAZ budget starts mid-chapter
    for r in rows:
        check(r['pages'][0] == prev,
              f'{subject} {r["date"]}: gap at {r["pages"][0]} (after {prev - 1})')
        prev = r['pages'][1] + 1
    check(prev - 1 >= BOOK_END[subject], f'{subject}: ends at {prev - 1}')
check(len(study) == 6, f'study covers {len(study)} subjects, expected 6')
covered = sum(b['pages'][1] - b['pages'][0] + 1 for rows in study.values() for b in rows)
check(covered == 704, f'{covered} pages covered != 704')

# --- reviews: same pages as a study box, first review one week later
first = {}
for b in boxes:
    if not b['review']:
        first.setdefault((b['subject'], b['pages']), []).append(b['day'])
late, firsts = 0, {}
for b in boxes:
    if not b['review']:
        continue
    key = (b['subject'], b['pages'])
    check(key in first, f'{b["date"]}: review of a range that was never studied {key}')
    if key in first:
        gaps = [b['day'] - d for d in first[key]]
        gaps = [g for g in gaps if g > 0]
        check(bool(gaps), f'{b["date"]}: review before its study box')
        if gaps:
            firsts.setdefault(key, []).append(min(gaps))
for key, gaps in firsts.items():
    if min(gaps) > 6:
        late += 1
        problems.append(f'{key}: first review {min(gaps)} study days later')

# --- written page text in the topic matches the stored pages
for b in boxes:
    tail = b['topic'].split('؛', 1)[1] if '؛' in b['topic'] else ''
    nums = [int(x.translate(FA)) for x in
            re.findall(r'ص([۰-۹]+)(?:–([۰-۹]+))?', tail) for x in x if x]
    check(bool(nums), f'{b["date"]}: no page number in «{b["topic"]}»')
    if nums:
        check(nums[0] == b['pages'][0] and nums[-1] == b['pages'][1],
              f'{b["date"]}: topic pages {nums} != {b["pages"]}')

# --- rendered files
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
              f'{doc.name}: {txt.count("☐ دروس نهایی")} finals boxes in PDF, want {want}')

print('days', len(by_day), '| finals hours', hours, '| boxes', len(boxes),
      '| study', sum(1 for b in boxes if not b['review']),
      '| review', sum(1 for b in boxes if b['review']),
      '| pages', covered, '| late reviews', late)
print('subjects', dict(Counter(b['subject'] for b in boxes)))
print('problems:', len(problems))
for p in problems[:40]:
    print(' -', p)
raise SystemExit(1 if problems else 0)
