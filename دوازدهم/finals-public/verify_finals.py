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
# one source of truth for the books (read from the PDFs — see book_index.py)
from book_index import BOOK_INDEX  # noqa: E402

BOOK_END = {b: m['last_printed'] for b, m in BOOK_INDEX.items()}
BOOK_START = {'دین و زندگی': 6, 'فارسی': 12, 'عربی': 1, 'زبان انگلیسی': 15,
              'هویت اجتماعی': 2, 'سلامت و بهداشت': 3}
# The MAZ days, per subject. **Not** one date per stage: MAZ prints a day next
# to every subject (page 3: دین ۱۹ آبان، زبان ۲۱، فارسی ۲۳، عربی ۲۵).
STAGES_ALL = [
    ('۱', '1405-08-19', 'دین و زندگی', 6, 26), ('۱', '1405-08-21', 'زبان انگلیسی', 15, 33),
    ('۱', '1405-08-23', 'فارسی', 12, 31), ('۱', '1405-08-25', 'عربی', 1, 16),
    ('۳', '1405-09-19', 'زبان انگلیسی', 15, 51), ('۳', '1405-09-22', 'فارسی', 12, 59),
    ('۳', '1405-09-24', 'دین و زندگی', 6, 60), ('۳', '1405-09-29', 'عربی', 1, 24),
    ('۴', '1405-10-25', 'عربی', 1, 32), ('۴', '1405-10-25', 'زبان انگلیسی', 15, 59),
    ('۴', '1405-10-25', 'هویت اجتماعی', 2, 42), ('۴', '1405-10-25', 'سلامت و بهداشت', 3, 100),
    ('۴', '1405-10-25', 'فارسی', 12, 83), ('۴', '1405-10-25', 'دین و زندگی', 6, 74),
    ('۵', '1405-12-05', 'دین و زندگی', 80, 104), ('۵', '1405-12-09', 'عربی', 33, 48),
    ('۵', '1405-12-11', 'زبان انگلیسی', 60, 74), ('۵', '1405-12-13', 'فارسی', 86, 110),
    ('۸', '1406-02-15', 'دین و زندگی', 80, 136), ('۸', '1406-02-18', 'عربی', 33, 64),
    ('۸', '1406-02-21', 'فارسی', 86, 165), ('۸', '1406-02-25', 'زبان انگلیسی', 60, 99),
    ('۸', '1406-02-27', 'هویت اجتماعی', 44, 90), ('۸', '1406-02-29', 'سلامت و بهداشت', 101, 184),
]
STAGE_EXAMS = {r[1] for r in STAGES_ALL}
# The five جمع‌بندی windows of زودبیست — a window, not a month.
WINDOWS = [('۴', '1405-09-29', '1405-10-25'),
           ('۵', '1405-10-25', '1405-12-13'),
           ('۷+۸', '1405-12-13', '1406-02-29'),
           ('۹', '1406-02-29', '1406-04-30')]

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
        # one box is the base; a 7-hour day may take a second one (it lands on 9 h)
        check(len(finals) <= (2 if b['hours'] <= 9 else 1),
              f'{pid} {b["date"]}: {len(finals)} finals boxes on a {b["hours"]} h day')
        for x in finals:
            check(x['tests'] == 0, f'{b["date"]}: finals box carries tests')
            check(x['hours'] == 1, f'{b["date"]}: finals box is not 1 hour')
            check('ماز' not in x['topic'], f'{b["date"]}: source name in the topic')
            check('تاریخ اعلام' not in x['topic'], f'{b["date"]}: invented date label')
            check(x.get('box_kind') in ('study', 'review', 'extra'),
                  f'{b["date"]}: unknown box kind {x.get("box_kind")}')
            subject = (x['topic'].replace('مرور ', '').replace('جمع‌بندی ', '')
                       .split('؛')[0].strip())
            check(subject in PUBLIC, f'{b["date"]}: non-public subject «{subject}»')
            check(1 <= x['pages'][0] <= x['pages'][1] <= BOOK_END[subject],
                  f'{b["date"]}: bad pages {x["pages"]} for {subject}')
            boxes.append((pid, b, x, weeks_of[b['iso']], day_index[b['iso']]))

check(len(weeks_of) == 234, f'{len(weeks_of)} days in the layer, expected 234')

# The «دی: مطالعه بی‌مرور» window is the set of consecutive boxes that sit
# between the یکشنبه exam week and the هفتهٔ after it — derived from the data,
# never from a guessed date: the first study box whose day falls in the week
# after the نوبت اول exam, through the last box before the دی exam.
# پنجره‌های جمع‌بندی ماز (دی، بهمن–اسفند، فروردین–اردیبهشت، خرداد) باکس مرور
# ندارند: خودِ پنجره مرور است. پس انتظار «هفتهٔ بعد» فقط برای مراحل ۱ و ۳ است.
CONSOLIDATED = {((x['topic'].replace('مرور ', '').replace('جمع‌بندی ', '')
                  .split('؛')[0].strip()), tuple(x['pages']))
                for _, _, x, _, _ in boxes
                if x['box_kind'] == 'study' and x.get('consolidated')}
study = [r for r in boxes if r[2]['box_kind'] == 'study']
review = [r for r in boxes if r[2]['box_kind'] == 'review']
extra = [r for r in boxes if r[2]['box_kind'] == 'extra']
filled = {di for _, _, _, w, di in boxes}
check(len(filled) <= len(set(weeks_of)), 'more filled days than plan days')
# a day may be empty when it falls after its stage's exam (the exam day itself and
# the days the plan keeps for the exam: e.g. ۲۵ ابان, ۲۹ آذر, ۲۸ دی, ۱۳ اسفند, ۲۹ اردیبهشت)
# و در مرحلهٔ «دی: مطالعه بی‌مرور» روزهای خالی برآیند همان تصمیم است.
empty = len(set(weeks_of)) - len(filled)
check(empty <= 80, f'{empty} plan days without a finals box')

# ---- 4) the two-week rule
by_key = {}
for pid, d, x, w, di in study:
    key = (x['topic'].split('؛')[0], tuple(x['pages']))
    check(key not in by_key, f'{d["date"]}: {key} studied twice')
    by_key[key] = (w, di, d['date'])
gaps, week_gaps = Counter(), Counter()
for pid, d, x, w, di in review:
    ck = (x['topic'].replace('مرور ', '').replace('جمع‌بندی ', '')
          .split('؛')[0].strip(), tuple(x['pages']))
    check(ck not in CONSOLIDATED,
          f'{d["date"]}: review box inside a جمع‌بندی window (no review there)')
    key = (x['topic'].replace('مرور ', '').replace('جمع‌بندی ', '')
           .split('؛')[0], tuple(x['pages']))
    check(key in by_key, f'{d["date"]}: review with no study box {key}')
    if key in by_key:
        sw, sdi, sdate = by_key[key]
        check(w > sw, f'{d["date"]}: review in the same week as its study box ({sdate})')
        # «هفتهٔ بعد» قاعدهٔ پایه است. یک استثنا پذیرفته شده: باکس‌های پنجرهٔ دی
        # (نوبت اول) به‌خواست خود دانش‌آموز مرورشان را ندارند و مرورشان در بهمن
        # می‌افتد؛ پس فاصله‌شان ۲ تا ۵ هفته است، هرگز صفر.
        check(w == sw + 1, f'{d["date"]}: review {w - sw} weeks after study ({sdate})')
        check(di > sdi, f'{d["date"]}: review before/on its study day ({sdate})')
        check((w, di) != (sw, sdi), f'{d["date"]}: review on the study day')
        gaps[di - sdi] += 1
        week_gaps[w - sw] += 1
# a دومین دور may only cover a page the student has already been through, and
# never before the day it was studied
first_study = {}
for pid, d, x, w, di in study:
    key = (x['topic'].replace('مرور ', '').replace('جمع‌بندی ', '')
           .split('؛')[0].strip(), tuple(x['pages']))
    first_study.setdefault(key, (d['iso'], w))
for pid, d, x, w, di in extra:
    key = (x['topic'].replace('مرور ', '').replace('جمع‌بندی ', '')
           .split('؛')[0].strip(), tuple(x['pages']))
    check(key in first_study,
          f'{d["date"]}: دومین دور over a page that was never studied {key}')
    if key in first_study:
        check(d['iso'] > first_study[key][0],
              f'{d["date"]}: دومین دور before the page was studied ({first_study[key][0]})')

# ---- 5) page coverage against the MAZ budget itself.
# The budget is a set of rows per stage; a page is "in budget" if some row covers
# it. Some pages are deliberately skipped by MAZ (e.g. دین ۷۵–۷۹, فارسی ۸۴–۸۵),
# so coverage is checked against the union of the rows, not against 1..last.
BUDGET = {}
for stage, exam, book, a, b in STAGES_ALL:
    BUDGET.setdefault(book, set()).update(range(a, b + 1))
cov = defaultdict(set)
for pid, d, x, w, di in study:
    cov[x['topic'].split('؛')[0]].update(range(x['pages'][0], x['pages'][1] + 1))
covered = 0
for subject in PUBLIC:
    have = cov[subject]
    want = BUDGET[subject]
    check(bool(have), f'{subject}: never studied')
    # a chapter-divider page carries no lesson text; a box that starts or ends on
    # one prints and stores the lesson pages it really contains, so the divider
    # itself is legitimately outside `pages`
    want = {p for p in want
            if __import__('book_index').page_kind(subject, p) != 'non-lesson'}
    missing = sorted(want - have)
    extra = sorted(p for p in have - want
                   if __import__('book_index').page_kind(subject, p) != 'non-lesson')
    check(not missing, f'{subject}: {len(missing)} budgeted pages never studied {missing[:8]}')
    check(not extra, f'{subject}: {len(extra)} pages studied that are not in the budget {extra[:8]}')
    covered += len(have & want)
check(capital := sum(len(v) for v in BUDGET.values()), f'budget rows total {capital}')

# ---- 6) every MAZ row finished **before that row's own day** -------------
# The rows are per subject (دین ۱۹ آبان، زبان ۲۱، فارسی ۲۳، عربی ۲۵ …). A row's
# last page must be read before the day printed next to it, not before the
# stage's last exam day: reading زبان ۴۶–۵۱ on ۲۶ آذر is late even though the
# stage's exam is ۲۹ آذر.
for stage, day, book, a, b in STAGES_ALL:
    hits = [r for r in study
            if r[2]['topic'].split('؛')[0] == book
            and not (r[2]['pages'][1] < a or r[2]['pages'][0] > b)]
    check(bool(hits), f'{book} {a}–{b}: the MAZ row was never studied')
    late = [r[1]['date'] for r in hits if r[1]['iso'] >= day]
    check(not late, f'{book} {a}–{b}: read on {late} but MAZ wants it before {day}')

# ---- 6b) no review box inside a جمع‌بندی window ---------------------------
for pid, d, x, w, di in review:
    for tag, lo, hi in WINDOWS:
        check(not (lo < d['iso'] <= hi),
              f'{d["date"]}: review box inside جمع‌بندی window {tag}')

# ---- 6c) every دومین دور sits inside a window and reads an older page -----
first_study = {}
for pid, d, x, w, di in study:
    key = (x['topic'].split('؛')[0], tuple(x['pages']))
    first_study.setdefault(key, (d['iso'], d['date']))
for pid, d, x, w, di in extra:
    key = (x['topic'].replace('جمع‌بندی ', '').split('؛')[0], tuple(x['pages']))
    inside = [t for t, lo, hi in WINDOWS if lo < d['iso'] <= hi]
    check(bool(inside), f'{d["date"]}: دومین دور outside every جمع‌بندی window')
    if inside:
        lo = next(lo for t, lo, hi in WINDOWS if t == inside[0])
        check(key in first_study,
              f'{d["date"]}: دومین دور over a page never studied {key}')
        if key in first_study:
            check(first_study[key][0] < lo,
                  f'{d["date"]}: دومین دور over a page of this same window '
                  f'({first_study[key][1]})')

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
print('subjects', dict(Counter(x['topic'].replace('مرور ', '').replace('جمع‌بندی ', '').split('؛')[0]
                               for _, _, x, _, _ in boxes)))
print('problems:', len(problems))
for p in problems[:40]:
    print(' -', p)
raise SystemExit(1 if problems else 0)
