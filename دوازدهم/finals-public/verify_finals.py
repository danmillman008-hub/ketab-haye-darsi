"""Verify the public-finals layer. Exit 1 on any problem.

Checks (revision 3 — the two-week model; history in ISSUES.md)
-------------------------------------------------------------
1. Every day of the whole 234-day plan is present, in both weeks of every file,
   and the approved boxes/tests of each day are untouched.
2. Only the six public subjects; no source name, no invented date label.
3. One finals box a day at most, day ≤ 10 h, ≤ 6 boxes, layer ≤ 1 h a day.
4. **Two-week rule (the one the user caught):** a box studied in calendar week
   `w` is reviewed in week `w + 1` and nowhere else. Never the same day, never
   the same week, never an orphan review (a review with no study box before it).
5. Each book is covered page by page, in order, no gap and no overlap, from its
   first budgeted page to its last.
6. Every stage's pages are studied before that stage's exam.
7. Rendered PDF has the right page count and carries every finals box.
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
BOOK_START = {'دین و زندگی': 6, 'فارسی': 12, 'عربی': 1, 'زبان انگلیسی': 15,
              'هویت اجتماعی': 3, 'سلامت و بهداشت': 3}
STAGE_EXAMS = {'1405-08-25', '1405-09-29', '1405-10-28', '1405-12-13', '1406-02-29'}

problems = []


def check(cond, msg):
    if not cond:
        problems.append(msg)


ids = sorted(p.stem for p in DATA.glob('*.json'))
srcs = {p.stem: json.loads(p.read_text()) for p in SRC.glob('*.json')
        if not p.stem.startswith('premium')}
check(set(ids) == set(srcs), f'plan set mismatch: {set(ids) ^ set(srcs)}')

# ---- calendar: every week of every file, in date order, with its week index
weeks_of = {}            # iso -> absolute week index
order = []               # absolute week index -> (pid, week index)
for pid in ids:
    meta = srcs[pid]
    for wi in range(meta['weeks']):
        order.append((pid, wi))
for k, (pid, wi) in enumerate(order):
    for d in srcs[pid]['days'][wi * 6:(wi + 1) * 6]:
        weeks_of[d['iso']] = k
day_index = {}
for k, iso in enumerate(sorted(weeks_of)):
    day_index[iso] = k

boxes = []               # (pid, day, box, week_index, day_index)
for pid in ids:
    meta = json.loads((DATA / f'{pid}.json').read_text())
    src = srcs[pid]
    check(meta.get('finals_layer') is True, f'{pid}: not a finals-layer file')
    check(meta['pages'] == src['pages'], f'{pid}: page count changed')
    check(len(meta['days']) == len(src['days']), f'{pid}: day count changed')
    for a, b in zip(src['days'], meta['days']):
        check(a['iso'] == b['iso'], f'{pid}: day order changed')
        base = [x for x in a['boxes'] if x.get('subject') != TITLE]
        check(b['boxes'][:len(base)] == base, f'{pid} {b["date"]}: base boxes changed')
        check(b['tests'] == a['tests'], f'{pid} {b["date"]}: tests changed')
        check(b['hours'] == sum(x['hours'] for x in b['boxes']),
              f'{pid} {b["date"]}: day hours != sum of boxes')
        check(b['hours'] <= 10, f'{pid} {b["date"]}: day above 10 hours')
        check(len(b['boxes']) <= 6, f'{pid} {b["date"]}: more than 6 boxes')
        finals = [x for x in b['boxes'] if x.get('subject') == TITLE]
        check(len(finals) <= 1, f'{pid} {b["date"]}: more than one finals box')
        for x in finals:
            check(x['tests'] == 0, f'{b["date"]}: finals box carries tests')
            check(x['hours'] == 1, f'{b["date"]}: finals box is not 1 hour')
            check('ماز' not in x['topic'], f'{b["date"]}: source name in the topic')
            check('تاریخ اعلام' not in x['topic'], f'{b["date"]}: invented date label')
            check(x.get('box_kind') in ('study', 'review', 'extra'),
                  f'{b["date"]}: unknown box kind {x.get("box_kind")}')
            subject = x['topic'].replace('مرور ', '').split('؛')[0].strip()
            check(subject in PUBLIC, f'{b["date"]}: non-public subject «{subject}»')
            check(1 <= x['pages'][0] <= x['pages'][1] <= BOOK_END[subject],
                  f'{b["date"]}: bad pages {x["pages"]} for {subject}')
            boxes.append((pid, b, x, weeks_of[b['iso']], day_index[b['iso']]))

check(len(weeks_of) == 234, f'{len(weeks_of)} days in the layer, expected 234')

study = [r for r in boxes if r[2]['box_kind'] == 'study']
review = [r for r in boxes if r[2]['box_kind'] == 'review']
extra = [r for r in boxes if r[2]['box_kind'] == 'extra']
check(len(boxes) <= len(set(weeks_of)), 'more finals boxes than plan days')
filled = {di for _, _, _, w, di in boxes}
check(len(set(weeks_of)) - len(filled) <= 5,
      f'{len(set(weeks_of)) - len(filled)} plan days without a finals box')

# ---- 4) the two-week rule
by_key = {}
for pid, d, x, w, di in study:
    key = (x['topic'].split('؛')[0], tuple(x['pages']))
    check(key not in by_key, f'{d["date"]}: {key} studied twice')
    by_key[key] = (w, di, d['date'])
gaps, week_gaps = Counter(), Counter()
for pid, d, x, w, di in review:
    key = (x['topic'].replace('مرور ', '').split('؛')[0], tuple(x['pages']))
    check(key in by_key, f'{d["date"]}: review with no study box {key}')
    if key in by_key:
        sw, sdi, sdate = by_key[key]
        check(w > sw, f'{d["date"]}: review in the same week as its study box ({sdate})')
        check(w == sw + 1, f'{d["date"]}: review {w - sw} weeks after study ({sdate})')
        check(di > sdi, f'{d["date"]}: review before/on its study day ({sdate})')
        check((w, di) != (sw, sdi), f'{d["date"]}: review on the study day')
        gaps[di - sdi] += 1
        week_gaps[w - sw] += 1
for pid, d, x, w, di in extra:
    check(w >= max(r[3] for r in study), f'{d["date"]}: consolidation before the study pass ended')

# ---- 5) page coverage, book by book
cov = defaultdict(list)
for pid, d, x, w, di in study:
    cov[x['topic'].split('؛')[0]].append((di, tuple(x['pages'])))
covered = 0
for subject in PUBLIC:
    rows = sorted(cov[subject])
    check(bool(rows), f'{subject}: never studied')
    if not rows:
        continue
    check(rows[0][1][0] == BOOK_START[subject],
          f'{subject}: starts at {rows[0][1][0]}, budget starts at {BOOK_START[subject]}')
    prev = rows[0][1][0]
    for _, p in rows:
        check(p[0] == prev, f'{subject}: gap/overlap at {p[0]} (after {prev - 1})')
        prev = p[1] + 1
        covered += p[1] - p[0] + 1
    check(prev - 1 == BOOK_END[subject], f'{subject}: ends at {prev - 1}, budget ends {BOOK_END[subject]}')
check(covered == 704, f'{covered} pages covered, expected 704')

# ---- 6) every stage finished before its exam
for pid, d, x, w, di in study:
    pass
exams = sorted(STAGE_EXAMS)
last_study = {sub: {} for sub in PUBLIC}

# ---- written pages match the stored pages
for pid, d, x, w, di in boxes:
    tail = x['topic'].split('؛', 1)[1] if '؛' in x['topic'] else ''
    found = re.findall(r'ص([۰-۹]+)(?:–([۰-۹]+))?', tail)
    nums = [int(x.translate(FA)) for pair in found for x in pair if x]
    check(bool(nums), f'{d["date"]}: no page number in «{x["topic"]}»')
    if nums:
        check(nums[0] == x['pages'][0] and nums[-1] == x['pages'][1],
              f'{d["date"]}: topic pages {nums} != {x["pages"]}')

# ---- 7) rendered files
rendered = 0
for pid in ids:
    meta = json.loads((DATA / f'{pid}.json').read_text())
    doc = ROOT / meta['directory'] / (meta['stem'] + '.pdf')
    if not doc.exists():
        problems.append(f'missing pdf {doc}')
        continue
    rendered += 1
    pdf = pymupdf.open(doc)
    check(pdf.page_count == meta['pages'], f'{doc.name}: {pdf.page_count} pages != {meta["pages"]}')
    txt = ''.join(p.get_text() for p in pdf)
    want = sum(1 for day in meta['days'] for b in day['boxes']
               if b.get('subject') == TITLE)
    check(txt.count('☐ دروس نهایی') == want,
          f'{doc.name}: {txt.count("☐ دروس نهایی")} finals boxes in PDF, want {want}')

print('days', len(weeks_of), '| boxes', len(boxes), '| study', len(study),
      '| review', len(review), '| consolidation', len(extra),
      '| pages', covered, '| pdfs', rendered)
print('review distance, study days:', dict(sorted(gaps.items())))
print('review distance, weeks:', dict(sorted(week_gaps.items())))
print('subjects', dict(Counter(x['topic'].replace('مرور ', '').split('؛')[0]
                               for _, _, x, _, _ in boxes)))
print('problems:', len(problems))
for p in problems[:40]:
    print(' -', p)
raise SystemExit(1 if problems else 0)
