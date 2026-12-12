"""Read the MAZ «زودبیست» budget straight out of the PDF, and diff it with the plan.

Why this file exists
--------------------
Three revisions in a row were built on a *skimmed* budget table: a column was
taken for something it was not (each subject's own day vs. the stage's last
day), one whole stage (۹) was missed because only «the page that mattered» was
read, and مرحله ۴'s date was invented (the table has **no تاریخ column** at
all; the stage's own header says its exams run **۱ تا ۱۸ دی**). The student's
instruction is now explicit: **the whole 8-page PDF is read from first to last,
and no schedule change happens before that.**

This module is that reading, in code. `parse()` returns every table row of the
brochure with its page, stage, subject, page span and printed date. `check()`
compares it row for row with `STAGES` / `BUDGET_SPAN` in `build_finals.py`, so a
dropped, re-typed or invented row fails loudly.

    .venv/bin/python دوازدهم/finals-public/maz_source.py           # print
    .venv/bin/python دوازدهم/finals-public/maz_source.py --check    # diff

Two quirks of this PDF, both discovered the hard way (see ISSUES.md)
--------------------------------------------------------------------
1. The font writes Persian in *presentation forms*, and NFKC leaves visual
   join gaps as spaces («چها رم», «دی ما ه»). Every keyword is therefore
   matched on the space-free string.
2. In the extracted text a page range reads **«END تا START»**: «۲۶  ﺗﺎ۶» is
   صفحه‌های ۶ تا ۲۶. The same rule holds for «درس های ۳ تا ۱» = درس ۱ تا ۳.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PDF = ROOT / 'google_drive/SXNhjBt5D4S88rHfPgVN8ZRJcibHi9NISzwJPXtO.pdf'

FA = str.maketrans('۰۱۲۳۴۵۶۷۸۹', '0123456789')

PUBLIC = ['دین و زندگی', 'فارسی', 'عربی', 'زبان انگلیسی', 'هویت اجتماعی', 'سلامت و بهداشت']

SUBJECTS = {'دین و زندگی': 'دین و زندگی', 'فارسی': 'فارسی', 'عربی': 'عربی',
            'زبان انگلیسی': 'زبان انگلیسی', 'هویت اجتماعی': 'هویت اجتماعی',
            'سلامت و بهداشت': 'سلامت و بهداشت', 'زیست شناسی': 'زیست‌شناسی',
            'شیمی': 'شیمی', 'فیزیک': 'فیزیک', 'ریاضی': 'ریاضی'}

STAGE_WORD = {'اول': '۱', 'دوم': '۲', 'سوم': '۳', 'چهارم': '۴', 'پنجم': '۵',
              'ششم': '۶', 'هفتم': '۷', 'هشتم': '۸', 'نهم': '۹'}

MONTHS = ['فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور',
          'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند']

# The stage headings, as printed (page 1 also lists the nine windows).
STAGE_TITLE = {
    '۱': ('مرحله اول زودبیست: شروع جمع‌بندی تشریحی دروس عمومی', '(۱۹ تا ۲۵ آبان)'),
    '۲': ('مرحله دوم زودبیست: جمع‌بندی تشریحی دروس اختصاصی', '(۷ تا ۱۵ آذر)'),
    '۳': ('مرحله سوم زودبیست: جمع‌بندی تشریحی دروس عمومی', '(۱۹ تا ۲۹ آذر)'),
    '۴': ('مرحله چهارم زودبیست: جمع‌بندی نیم‌سال اول؛ تمرین واقعی برای گرفتن در امتحانات دی‌ماه',
          '(آزمون‌ها از ۱ تا ۱۸ دی‌ماه فعال‌اند؛ جدول **ستون تاریخ ندارد**)'),
    '۵': ('مرحله پنجم زودبیست: جمع‌بندی تشریحی دروس عمومی', '(۵ تا ۱۳ اسفند)'),
    '۶': ('مرحله ششم زودبیست: جمع‌بندی تشریحی دروس اختصاصی', '(۱۶ تا ۲۴ اسفند)'),
    '۷': ('مرحله هفتم زودبیست: جمع‌بندی تشریحی نیم‌سال دوم — دروس اختصاصی', '(۵ تا ۱۱ اردیبهشت)'),
    '۸': ('مرحله هشتم زودبیست: جمع‌بندی تشریحی نیم‌سال دوم — دروس عمومی', '(۱۵ تا ۲۹ اردیبهشت)'),
    '۹': ('مرحله نهم زودبیست: آزمون‌های جامع شبیه‌ساز نهایی؛ یک روز قبل از امتحان نهایی هر درس',
          '(خردادماه)'),
}

# Which stage each printed heading belongs to, in reading order of the brochure.
STAGE_OF_PAGE = {3: ['۱', '۲'], 4: ['۳'], 5: ['۴'], 6: ['۵', '۶'], 7: ['۷', '۸'], 8: ['۹']}


def norm(s: str) -> str:
    s = unicodedata.normalize('NFKC', s)
    s = s.replace('ي', 'ی').replace('ك', 'ک').replace('ۀ', 'ه').replace('ة', 'ه')
    s = s.replace('\u200c', ' ').replace('\u200f', ' ').replace('\u200e', ' ')
    s = re.sub(r'[\u064b-\u0652]', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def tight(s: str) -> str:
    return norm(s).replace(' ', '')


def _lines(page):
    """The page's lines by y (the `dict` extraction keeps them whole)."""
    out = []
    for blk in page.get_text('dict')['blocks']:
        for ln in blk.get('lines', []):
            t = ''.join(s['text'] for s in ln['spans'])
            if norm(t):
                out.append((round(ln['bbox'][1], 1), norm(t)))
    return sorted(out)


def _f32(s: str) -> int:
    return int(s.translate(FA))


def _range(line: str):
    """«۶ تا ۲۶» printed as «۲۶  ﺗﺎ۶» — first number is the END."""
    m = re.search(r'([۰-۹]+)تا([۰-۹]+)', tight(line))
    if not m:
        return None
    return _f32(m.group(2)), _f32(m.group(1))     # start, end


def _date(line: str):
    t = tight(line)
    t = t.translate(FA)
    for mn in sorted(MONTHS, key=len, reverse=True):
        m = re.search(r'([0-9]+)' + mn, t) or re.search(mn + r'([0-9]+)', t)
        if m:
            return f'{int(m.group(1))} {mn}'
    return None


def _stage_of(tx: str):
    """«مرحله چهارم زودبیست» / «سوم زودبیست: … -مرحله» — the stage of a heading."""
    names = '|'.join(STAGE_WORD)
    m = (re.search(r'مرحله(' + names + r')', tx)
         or re.search(r'(' + names + r')زودبیست', tx))
    return STAGE_WORD[m.group(1)] if m else None


def parse():
    """Every table row of the brochure, page by page, in reading order.

    Each row: page, stage, subject, first, last (None when MAZ prints no page
    range), date (None when the table has no تاریخ column), raw text.
    """
    import pymupdf
    doc = pymupdf.open(PDF)
    rows, stage = [], None
    for pno, page in enumerate(doc, start=1):
        if pno < 3:
            continue
        cur = None
        for y, text in _lines(page):
            tx = tight(text)
            # a stage heading closes the open row and switches the stage
            if 'زودبیست' in tx:
                if cur:
                    rows.append(cur)
                    cur = None
                stage = _stage_of(tx) or stage
                continue
            if not stage or y < 150:
                continue
            # a subject line opens a row: «۳ دین و زندگی» / «سلامت و بهداشت»
            head = None
            for name, label in SUBJECTS.items():
                if tx.strip('۳') == tight(name):
                    head = label
                    break
            if head:
                if cur:
                    rows.append(cur)
                cur = dict(page=pno, stage=stage, subject=head, first=None,
                           last=None, date=None, raw=[text])
                continue
            if cur is None:
                continue
            cur['raw'].append(text)
            if 'صفحه' in tx and cur['first'] is None:
                r = _range(text)
                if r:
                    cur['first'], cur['last'] = r
            if cur['date'] is None:
                d = _date(text)
                if d:
                    cur['date'] = d
        if cur:
            rows.append(cur)
            cur = None
    for r in rows:
        r['raw'] = ' / '.join(r['raw'])
    return rows


def check():
    """The PDF against the plan. Returns (problems, rows)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build_finals import STAGES, BUDGET_SPAN, STAGE_ORDER, STAGE_EXAM

    problems = []
    rows = parse()
    public = [r for r in rows if r['subject'] in PUBLIC and r['first']]
    want = sorted((r['stage'], r['subject'], r['first'], r['last']) for r in public)
    have = sorted((s, b, a, z) for s, _, b, a, z in STAGES)
    for row in want:
        if row not in have:
            problems.append(f'PDF has a row the plan does not: {row}')
    for row in have:
        if row not in want:
            problems.append(f'the plan has a row the PDF does not: {row}')
    for book in PUBLIC:
        pages = [(r['first'], r['last']) for r in public if r['subject'] == book]
        if not pages:
            continue
        lo, hi = min(p[0] for p in pages), max(p[1] for p in pages)
        if BUDGET_SPAN.get(book) != (lo, hi):
            problems.append(f'{book}: BUDGET_SPAN {BUDGET_SPAN.get(book)} != PDF {(lo, hi)}')
    # a printed date must be the plan's deadline for that row
    for r in public:
        if not r['date']:
            continue
        day, mon = r['date'].split()
        plan = [e for s, e, b, a, z in STAGES
                if s == r['stage'] and b == r['subject'] and (a, z) == (r['first'], r['last'])]
        if plan and plan[0] != _iso(r['stage'], int(day), mon):
            problems.append(f'{r["subject"]} م{r["stage"]}: PDF day {r["date"]}, '
                            f'plan {plan[0]}')
    # مرحلة ۴ has no date column — but its header names the exam window
    if STAGE_EXAM.get('۴') != '1405-10-18':
        problems.append(f'مرحله ۴: the header says «۱ تا ۱۸ دی», plan has {STAGE_EXAM.get("۴")}')
    if set(STAGE_ORDER) - set('۱۳۴۵۸۹'):
        problems.append(f'stage order carries a stage this layer must not read: {STAGE_ORDER}')
    return problems, rows


_MONTH_NO = {m: i for i, m in enumerate(MONTHS, start=1)}


def _iso(stage, day, month):
    """The plan's own synthetic ISO date for a printed «n ماه»."""
    year = 1405 if _MONTH_NO[month] >= 7 else 1406
    return f'{year}-{_MONTH_NO[month]:02d}-{day:02d}'


if __name__ == '__main__':
    allrows = parse()
    if '--check' in sys.argv:
        problems, _ = check()
        for p in problems:
            print('✗', p)
        print(f'problems: {len(problems)}')
        sys.exit(1 if problems else 0)
    for r in allrows:
        rng = f"{r['first']}–{r['last']}" if r['first'] else 'بدون بازه'
        print(f"ص{r['page']}  م{r['stage']}  {r['subject']:<16} {rng:>10}  {r['date'] or '—'}")
