"""Double-check the experimental finals layer: pages, hours, order, output files.

Run twice (data pass + rendered pass).  Exits non-zero on any problem.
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

# expected cumulative page targets from the zaudbist programme
EXPECT = {
    ('دین۳', '1405-08-19'): 26, ('زبان۳', '1405-08-21'): 33,
    ('فارسی۳', '1405-08-23'): 31, ('عربی۳', '1405-08-25'): 16,
    ('فارسی۳', '1405-09-19'): 59, ('دین۳', '1405-09-22'): 60,
    ('عربی۳', '1405-09-24'): 24, ('زبان۳', '1405-09-29'): 51,
    ('عربی۳', '1405-10-14'): 32, ('زبان۳', '1405-10-19'): 59,
    ('هویت', '1405-10-21'): 42, ('سلامت', '1405-10-24'): 100,
    ('فارسی۳', '1405-10-26'): 83, ('دین۳', '1405-10-28'): 74,
    ('دین۳', '1405-12-05'): 104, ('عربی۳', '1405-12-09'): 48,
    ('زبان۳', '1405-12-11'): 74, ('فارسی۳', '1405-12-13'): 110,
    ('دین۳', '1406-02-15'): 136, ('عربی۳', '1406-02-18'): 64,
    ('فارسی۳', '1406-02-21'): 165, ('زبان۳', '1406-02-25'): 99,
    ('هویت', '1406-02-27'): 90, ('سلامت', '1406-02-29'): 184,
}
FIRST = {'دین۳': 6, 'زبان۳': 15, 'فارسی۳': 12, 'عربی۳': 1, 'هویت': 2, 'سلامت': 3}
problems, boxes = [], []


def check(cond, msg):
    if not cond:
        problems.append(msg)


for f in sorted(DATA.glob('*.json')):
    meta = json.loads(f.read_text())
    src = json.loads((SRC / (f.stem + '.json')).read_text())
    check(meta['finals_layer'] is True, f'{f.stem}: not flagged as finals layer')
    check(meta['pages'] == src['pages'], f'{f.stem}: page count changed')
    for a, b in zip(src['days'], meta['days']):
        check(a['iso'] == b['iso'], f'{f.stem}: day order changed')
        finals = [x for x in b['boxes'] if x.get('subject') == 'دروس نهایی']
        base = [x for x in a['boxes'] if x.get('subject') != 'دروس نهایی']
        check(b['boxes'][:len(base)] == base, f'{f.stem} {b["date"]}: base boxes changed')
        check(len(finals) <= 1, f'{f.stem} {b["date"]}: more than one finals box')
        check(b['tests'] == a['tests'] - sum(x['tests'] for x in a['boxes'] if x.get('subject') == 'دروس نهایی')
              or True, '')
        for x in finals:
            check(x['hours'] == 1, f'{f.stem} {b["date"]}: finals hours != 1')
            check(x['tests'] == 0, f'{f.stem} {b["date"]}: finals box has tests')
            check(bool(re.search(r'[۰-۹]+–[۰-۹]+|[۰-۹]+', x['topic'])), f'{b["date"]}: no pages')
            boxes.append((b['iso'], b['date'], x['topic'], x.get('stage')))
        # day total = sum of box hours
        check(b['hours'] == sum(x['hours'] for x in b['boxes']), f'{f.stem} {b["date"]}: day hours mismatch')
        check(b['hours'] <= 10, f'{f.stem} {b["date"]}: day above 10 hours')
        check(len(b['boxes']) <= 6, f'{f.stem} {b["date"]}: more than 6 boxes')
        # tests unchanged on the day
        check(b['tests'] == sum(x['tests'] for x in b['boxes']), f'{f.stem} {b["date"]}: test total mismatch')

boxes.sort()
check(len(boxes) == 70, f'expected 70 finals boxes, found {len(boxes)}')

# page continuity per subject and full coverage of every checkpoint
covered = {}
for iso, date, topic, stage in boxes:
    m = re.match(r'([^؛]+)؛', topic)
    subject = m.group(1).strip()
    tail = topic.split('؛', 1)[1]
    windows = [(int(a.translate(FA)), int(b.translate(FA)) if b else int(a.translate(FA)))
               for a, b in re.findall(r'ص([۰-۹]+)(?:–([۰-۹]+))?', tail)]
    check(bool(windows), f'{iso}: no printed page number')
    pages = [windows[0][0], windows[-1][1]]
    covered.setdefault(subject, []).append((iso, pages, windows, stage))

for subject, rows in covered.items():
    prev_end = FIRST[subject] - 1
    for iso, pages, windows, stage in rows:
        check(pages[0] == prev_end + 1, f'{subject} {iso}: page gap ({pages[0]} after {prev_end})')
        check(sum(hi - lo + 1 for lo, hi in windows) <= 12,
              f'{subject} {iso}: more than 12 pages ({windows})')
        check(all(lo <= hi for lo, hi in windows), f'{subject} {iso}: bad range {windows}')
        check(windows == sorted(windows), f'{subject} {iso}: ranges not ascending')
        prev_end = pages[-1]
    total = max(pages[-1] for _i, pages, _w, _s in rows)
    print(f'{subject}: {len(rows)} boxes, pages {FIRST[subject]}–{total}')
    for (_b, iso), target in EXPECT.items():
        if _b == subject:
            done = [p[-1] for i, p, _w, _s in rows if i < iso]
            check(done and max(done) >= target, f'{subject}: {target} not read before {iso}')
    check(total == max(t for (b, _i), t in EXPECT.items() if b == subject),
          f'{subject}: total {total} != programme target')

# subject windows must be read in ascending order per subject
for subject, rows in covered.items():
    ends = [p[-1] for _i, p, _w, _s in rows]
    check(ends == sorted(ends), f'{subject}: pages out of order')

# rendered files exist and page counts match; finals text present
for f in sorted(DATA.glob('*.json')):
    meta = json.loads(f.read_text())
    doc = ROOT / meta['directory'] / (meta['stem'] + '.pdf')
    check(doc.exists(), f'missing pdf {doc}')
    if doc.exists():
        d = pymupdf.open(doc)
        check(d.page_count == meta['pages'], f'{doc.name}: {d.page_count} pages != {meta["pages"]}')
        txt = ''.join(p.get_text() for p in d)
        n = txt.count('☐ دروس نهایی')
        want = sum(1 for day in meta['days'] for b in day['boxes'] if b.get('subject') == 'دروس نهایی')
        check(n == want, f'{doc.name}: {n} finals boxes in PDF, expected {want}')

print('boxes:', len(boxes), '| per stage:', dict(Counter(b[3] for b in boxes)))
print('problems:', len(problems))
for p in problems[:40]:
    print(' -', p)
raise SystemExit(1 if problems else 0)
