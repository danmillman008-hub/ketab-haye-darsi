"""Independent audit of the finals layer against the six real textbooks.

The six PDFs are the source of truth (Drive folder «نهایی»).  This script does
not trust `BOOKS` / `BOOK_END` / `BOOK_START` from the builders: it re-reads the
books, then attacks the delivered JSON files.

A. Book level  — is `book_index.py` right?  Printed numbering, offset, last page,
                 unit order.  Any page in the program must exist in the PDF.
B. Coverage    — was every budgeted page studied exactly once and in order?
C. Content     — does the «درس» printed on each box match the lesson that really
                 occupies those pages?
D. Sheet level — 2 weeks per file, ≤ 10 h, ≤ 6 boxes, one finals box a day,
                 review exactly one week after its study box.

Run:  .venv/bin/python دوازدهم/finals-public/audit_against_books.py
Exit 1 if any hard problem is found.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import book_index as BI  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(__file__).resolve().parent / 'data'
BOOKS_DIR = ROOT / 'google_drive'
TITLE = 'دروس نهایی'
FA = str.maketrans('۰۱۲۳۴۵۶۷۸۹', '0123456789')
PUBLIC = list(BI.BOOK_INDEX)

problems: list[str] = []
warns: list[str] = []


def bad(msg):
    problems.append(msg)


def warn(msg):
    warns.append(msg)


# --------------------------------------------------------------------------
# reading a book
# --------------------------------------------------------------------------
def foot_numbers(page):
    """Every bare number printed in the bottom band of a page."""
    H = page.rect.height
    out = []
    for b in page.get_text('blocks'):
        if b[3] > H * 0.88:
            t = b[4].strip().translate(FA)
            if re.fullmatch(r'\d{1,3}', t):
                out.append(int(t))
    return out


def measure_offset(doc):
    """printed = pdf_index - offset.  Vote over every page that shows a number.

    The number is looked for in the bottom band first (where all six books print
    it); a few books also print it in the margin, so a second pass scans any
    bare number on the page.
    """
    votes = Counter()
    for i in range(doc.page_count):
        for n in foot_numbers(doc[i]):
            if -5 <= i - n <= 20:
                votes[i - n] += 1
    if votes:
        return votes.most_common(1)[0]
    for i in range(doc.page_count):
        for b in doc[i].get_text('blocks'):
            t = b[4].strip().translate(FA)
            if re.fullmatch(r'\d{1,3}', t) and -5 <= i - int(t) <= 20:
                votes[i - int(t)] += 1
    return votes.most_common(1)[0] if votes else (None, 0)


def read_book(subject):
    meta = BI.BOOK_INDEX[subject]
    path = BOOKS_DIR / f'{meta["code"]}.pdf'
    if not path.exists():
        bad(f'{subject}: {path.name} is missing from google_drive/ — cannot audit')
        return None
    doc = pymupdf.open(path)
    offset, votes = measure_offset(doc)
    printed = {i - offset for i in range(doc.page_count) if i - offset >= 1}
    return dict(doc=doc, offset=offset, votes=votes, printed=printed)


def check_book(subject, book):
    """A: every number in book_index.py against the PDF."""
    meta = BI.BOOK_INDEX[subject]
    doc, offset, printed = book['doc'], book['offset'], book['printed']
    if offset != meta['pdf_offset']:
        bad(f'{subject}: book_index pdf_offset={meta["pdf_offset"]}, '
            f'the PDF numbers its pages at offset {offset} ({book["votes"]} pages agree)')
    if doc.page_count != meta['pdf_pages']:
        bad(f'{subject}: pdf_pages={meta["pdf_pages"]}, file has {doc.page_count}')
    if meta['last_printed'] > max(printed):
        bad(f'{subject}: last_printed={meta["last_printed"]} but the file only reaches '
            f'ص{max(printed)}')
    units = meta['units']
    for (a, b, t), (a2, _, t2) in zip(units, units[1:]):
        if a2 <= b:
            bad(f'{subject}: «{t}» (…–ص{b}) overlaps «{t2}» (ص{a2}–…)')
        elif a2 > b + 1:
            # a gap is allowed only if those pages are front matter / a divider /
            # a شعرخوانی page — name them so a reader can judge
            gap_pages = list(range(b + 1, a2))
            kinds = {p: BI.page_kind(subject, p) for p in gap_pages}
            known = [meta.get('non_lesson', {}).get(p) for p in gap_pages]
            gap = f'ص{b+1}' if a2 == b + 2 else f'ص{b+1}–{a2-1}'
            if all(k == 'non-lesson' for k in kinds.values()):
                warn(f'{subject}: {gap} sits between lessons and is not part of one '
                     f'({"; ".join(str(k) for k in known)})')
            else:
                warn(f'{subject}: {gap} is not inside any lesson')
    if units and units[0][0] > min(printed):
        warn(f'{subject}: lessons start at ص{units[0][0]}; the file also prints '
             f'ص{min(printed)}–ص{units[0][0]-1} (cover, فهرست, divider)')
    if units and units[-1][1] > max(printed):
        bad(f'{subject}: «{units[-1][2]}» ends at ص{units[-1][1]}, past ص{max(printed)}')


DIACRITICS = dict.fromkeys(range(0x064B, 0x0653))
DIACRITICS.update(dict.fromkeys([0x0670, 0x0653, 0x0654, 0x0655, 0x0640,
                                 0x200c, 0x200d, 0x200e, 0x200f, 0x061c]))


def flat_text(text):
    """Diacritics, tatweel, ZWNJ and letter-form differences removed."""
    t = text.translate(DIACRITICS)
    t = (t.replace('\u0623', '\u0627').replace('\u0625', '\u0627')
          .replace('\u0622', '\u0627').replace('\u064a', '\u06cc')
          .replace('\u0643', '\u06a9'))
    t = re.sub(r'[\u0640\s\u200a\u200b]+', '', t)
    return t


ORDINALS = {'۱': 'اول', '۲': 'دوم', '۳': 'سوم', '۴': 'چهارم', '۵': 'پنجم',
            '۶': 'ششم', '۷': 'هفتم', '۸': 'هشتم', '۹': 'نهم', '۱۰': 'دهم',
            '۱۱': 'یازدهم', '۱۲': 'دوازدهم', '۱۳': 'سیزدهم', '۱۴': 'چهاردهم'}


def needed_words(subject, title):
    """The words that must be on the opening page of a unit."""
    if subject == 'فارسی':
        body = title.split(':', 1)[1]
        body = re.sub(r'[()\u0660-\u0669۰-۹0-9]', ' ', body)
        words = [w for w in re.split(r'[\s\u200c]+', body)
                 if len(w) >= 3 and w not in ('درس', 'آزاد', 'بومی')]
        return words or [title.split(':', 1)[1].strip()]
    if subject == 'عربی':
        body = title.split(':', 1)[1]
        return ['الدرس'] + [w for w in body.split() if len(w) >= 4][:1]
    return []


def heading_check(subject, book):
    """C0: the claimed opening page of every unit must carry that unit's marker.

    This is the strongest check in the audit: it never uses the unit table's page
    numbers, it opens the page and reads it.
    """
    doc, off = book['doc'], book['offset']
    out = []
    for a, b, t in BI.BOOK_INDEX[subject]['units']:
        if not (0 <= a + off < doc.page_count):
            out.append(f'{subject}: «{t}» claims ص{a}, which is outside the PDF')
            continue
        raw = doc[a + off].get_text()
        flat = flat_text(raw)
        num = t.split(':', 1)[0].split()[-1]
        if subject == 'زبان انگلیسی':
            ok = re.search(r'L\s*E\s*S\s*S\s*O\s*N', raw) is not None
            what = 'LESSON n'
        elif subject == 'دین و زندگی':
            ok = 'قرائت' in raw
            what = 'قرائت'
        elif subject == 'عربی':
            # the divider page at the head of each الدَّرس carries only the heading;
            # the text of the lesson starts on the page after it, so require the
            # heading alone
            ok = flat_text('الدرس') in flat
            what = '«الدرس»'
        elif subject == 'فارسی':
            words = needed_words(subject, t)
            ok = any(flat_text(w) in flat for w in words)
            what = ' or '.join(words)
        else:  # هویت / سلامت — «درس n» on the opening page
            word = ORDINALS.get(num, num)
            ok = ('درس' in flat) and (flat_text(word) in flat)
            what = f'«درس {word}»'
        if not ok:
            head = ' '.join(raw.split())[:70]
            out.append(f'{subject}: «{t}» claims to start on ص{a}, but ص{a} has no '
                       f'{what} (page starts «{head}»)')
    return out


# --------------------------------------------------------------------------
# the delivered program
# --------------------------------------------------------------------------
def load_boxes():
    out = []
    for f in sorted(DATA.glob('*.json')):
        d = json.loads(f.read_text())
        for wi in range(d.get('weeks', 0)):
            for day in d['days'][wi * 6:(wi + 1) * 6]:
                for b in day['boxes']:
                    if b.get('subject') == TITLE:
                        out.append(dict(file=f.stem, week=wi + 1, iso=day['iso'],
                                        date=day['date'], name=day['name'], **b))
    return out


def parse_topic(topic):
    """«مرور فارسی؛ …» / «جمع‌بندی فارسی؛ …» → (subject, a, b, lesson, review)"""
    review = topic.startswith('مرور ')
    for prefix in ('مرور ', 'جمع‌بندی '):
        if topic.startswith(prefix):
            topic = topic[len(prefix):]
            break
    t = topic
    parts = [p.strip() for p in t.split('؛')]
    if len(parts) < 3:
        return None
    subj = parts[0]
    # the box carries one «درس …؛ صa–b» per lesson, and the LAST ص range is the
    # end of the whole span.  Both must be read, and they must agree.
    ranges = re.findall(r'ص([۰-۹]+)(?:–([۰-۹]+))?', t)
    if not ranges:
        return None
    a = int(ranges[0][0].translate(FA))
    b = int((ranges[-1][1] or ranges[-1][0]).translate(FA))
    lesson = '؛'.join(parts[1:]).strip()
    return subj, a, b, lesson, review


def main():
    books, parsed, counters = {}, [], Counter()
    for s in PUBLIC:
        b = read_book(s)
        if b:
            books[s] = b
    if problems:
        return finish(books)

    for s in PUBLIC:
        check_book(s, books[s])
        for msg in heading_check(s, books[s]):
            bad(msg)

    boxes = load_boxes()
    if not boxes:
        bad('no finals boxes found in data/')
        return finish(books)

    studied = defaultdict(list)
    for b in boxes:
        p = parse_topic(b['topic'])
        if not p:
            bad(f'{b["file"]} {b["date"]}: cannot parse «{b["topic"]}»')
            counters['unparsed'] += 1
            continue
        subj, a, bp, lesson, review = p
        if subj not in PUBLIC:
            bad(f'{b["file"]} {b["date"]}: «{subj}» is not one of the six public books')
            continue
        n = BI.BOOK_INDEX[subj]['last_printed']
        if not (1 <= a <= bp <= n):
            bad(f'{b["file"]} {b["date"]}: {subj} ص{a}–{bp} is not a valid span (book is ص1–{n})')
            continue
        parsed.append((b, subj, a, bp, lesson, review))
        # Only the first read counts for the coverage/order check: a «دومین دور
        # جمع‌بندی» deliberately re-reads an earlier span on a later date, which
        # would otherwise look like an overlap running backwards.
        # MAZ's rows overlap on purpose (مرحله ۴ reads every book again from
        # its first page, مرحله ۸ repeats ۵), so the order check runs **inside
        # one stage**: a book is read front to back within a stage, and a later
        # stage starts it over.
        if not review and b.get('box_kind') == 'study':
            studied[(subj, b.get('stage'))].append((b['iso'], a, bp))

    # ---- B ---------------------------------------------------------------
    for subj in PUBLIC:
        rows = sorted((r for (s2, st), v in studied.items() if s2 == subj
                       for r in v), key=lambda r: (r[1], r[0]))
        if not rows:
            bad(f'{subj}: no study boxes at all')
            continue
        start = BI.BOOK_INDEX[subj]['units'][0][0]
        for st in sorted({k[1] for k in studied if k[0] == subj}, key=str):
            rows = sorted(studied[(subj, st)], key=lambda r: (r[1], r[0]))
            for (i1, a1, b1), (i2, a2, b2) in zip(rows, rows[1:]):
                if a2 <= b1:
                    bad(f'{subj} (مرحله {st}): ص{a2} is studied on {i2} but ص{b1} '
                        f'was already studied on {i1} (overlap or out of order)')
                elif a2 > b1 + 1:
                    counters['skipped'] += a2 - b1 - 1
                    warn(f'{subj} (مرحله {st}): ص{b1+1}–{a2-1} is skipped between {i1} and {i2}')
        rows = sorted((r for (s2, st), v in studied.items() if s2 == subj
                       for r in v), key=lambda r: (r[1], r[0]))
        first = rows[0][1]
        if first > start:
            warn(f'{subj}: ص{start}–{first-1} is never studied (starts at ص{first})')
        tail = rows[-1][2]
        last_lesson_end = BI.BOOK_INDEX[subj]['units'][-1][1]
        if tail < BI.BOOK_INDEX[subj]['last_printed']:
            warn(f'{subj}: study stops at ص{tail}; the book runs to '
                 f'ص{BI.BOOK_INDEX[subj]["last_printed"]} '
                 f'(last lesson ends ص{last_lesson_end})')

    # ---- C ---------------------------------------------------------------
    for b, subj, a, bp, lesson, review in parsed:
        real = BI.units_in(subj, a, bp)
        if not real:
            bad(f'{b["file"]} {b["date"]}: ص{a}–{bp} of {subj} is outside every lesson')
            continue
        real_names = [t for _, _, t in real]
        claimed = [c.strip() for c in lesson.split('·') if c.strip()]
        claimed_names = [c.split('؛')[0].strip() for c in claimed]
        if claimed_names != real_names:
            bad(f'{b["file"]} {b["date"]}: {subj} ص{a}–{bp} is labelled '
                f'{claimed_names} but the book has {real_names}')
            continue
        # and the page part of each lesson must match the real overlap
        spans = re.findall(r'ص([۰-۹]+)(?:–([۰-۹]+))?', lesson)
        for (lo, hi, name), (p1, p2) in zip(real, spans):
            got1 = int(p1.translate(FA))
            got2 = int((p2 or p1).translate(FA))
            if (got1, got2) == (lo, hi):
                continue
            # a difference is allowed only on pages that belong to no lesson
            # (a chapter divider read as part of the same sitting)
            edge = set(range(got1, got2 + 1)) - set(range(lo, hi + 1))
            if all(BI.page_kind(subj, p) == 'non-lesson' for p in edge):
                warn(f'{b["file"]} {b["date"]}: «{name}» prints ص{got1}–{got2}, '
                     f'which includes the non-lesson page(s) {sorted(edge)}')
            else:
                bad(f'{b["file"]} {b["date"]}: «{name}» is given ص{got1}–{got2} '
                    f'but ص{lo}–{hi} belongs to it in this span')

    # ---- D ---------------------------------------------------------------
    # A week block is six days; a printed SHEET is three days.  A 4-week file
    # therefore prints 8 sheets.  The user's rule is «both weeks of every printed
    # file carry finals boxes», i.e. every 2-sheet week pair must contain one.
    # The calendar is global: 39 week blocks in file order, 2 printed sheets each,
    # so a review may sit in the NEXT FILE.  Ranking days globally is the only way
    # to ask «one week later» of the whole 234-day plan.
    week_of, sheet_of = {}, {}
    k = 0
    for f in sorted(DATA.glob('*.json')):
        d = json.loads(f.read_text())
        for wi in range(d.get('weeks', 0)):
            for si in range(2):
                for day in d['days'][wi * 6 + si * 3: wi * 6 + si * 3 + 3]:
                    week_of[day['iso']] = k
                    sheet_of[day['iso']] = (k, si)
            k += 1
    counters['week_blocks'] = k

    for f in sorted(DATA.glob('*.json')):
        d = json.loads(f.read_text())
        for wi in range(d.get('weeks', 0)):
            days = d['days'][wi * 6:(wi + 1) * 6]
            fin = [x for day in days for x in day['boxes'] if x.get('subject') == TITLE]
            if not fin:
                # revision 13: no review and no جمع‌بندی box, so a week with no
                # first read is normal. It is a warning, not a defect.
                warn(f'{f.stem}: week {wi + 1} carries no finals box')
            for si in range(2):
                if not [x for day in days[si * 3:si * 3 + 3] for x in day['boxes']
                        if x.get('subject') == TITLE]:
                    counters['empty_sheets'] += 1
                    warn(f'{f.stem}: sheet {wi * 2 + si + 1} '
                         f'({days[si*3]["date"]}–{days[si*3+2]["date"]}) has no finals box')
            for day in days:
                hrs = sum(x.get('hours') or 0 for x in day['boxes'])
                # the student removed the ۱۰-hour ceiling: a day may now reach
                # ۱۲ hours, and no more («سقف ده ساعت را بشکن» — revision 16)
                if hrs > 12:
                    bad(f'{f.stem} {day["date"]}: {hrs} h in one day')
                if len(day['boxes']) > 6:
                    bad(f'{f.stem} {day["date"]}: {len(day["boxes"])} boxes in one day')
                nfin = sum(1 for x in day['boxes'] if x.get('subject') == TITLE)
                base_h = sum(x.get('hours') or 0 for x in day['boxes']
                             if x.get('subject') != TITLE)
                # one box a day is the rhythm; a second is allowed only on a 7 h
                # day and must not break the 10 h / 6 box ceiling
                if nfin > 2:
                    bad(f'{f.stem} {day["date"]}: {nfin} finals boxes in one day')
                if nfin == 2 and base_h != 7:
                    bad(f'{f.stem} {day["date"]}: 2 finals boxes on a {base_h} h day '
                        f'(only a 7 h day may take two)')

    # every review must sit in the week block after its study box, and never on
    # the same printed sheet
    stud = {}
    for b in boxes:
        p = parse_topic(b['topic'])
        if p and not p[4] and b.get('box_kind') == 'study':
            stud[b['topic']] = b
    for b in boxes:
        p = parse_topic(b['topic'])
        if not p or not p[4] or b.get('box_kind') != 'review':
            continue          # the خرداد «extra» boxes are a second pass, not reviews
        first = stud.get(b['topic'][len('مرور '):])
        if first is None:
            bad(f'{b["file"]} {b["date"]}: review «{b["topic"]}» has no study box')
            continue
        w1, w2 = week_of.get(first['iso']), week_of.get(b['iso'])
        # «هفتهٔ بعد» قاعدهٔ پایه است. استثنای پذیرفته‌شده: باکس‌های پنجرهٔ دی
        # (نوبت اول) به درخواست دانش‌آموز مرور همان هفته را ندارند و مرورشان در
        # بهمن می‌افتد، یعنی ۲ تا ۵ هفته بعد؛ هرگز صفر (همان هفته) نمی‌شود.
        di_box = bool(first.get('deferred'))
        if w1 is not None and w2 is not None:
            if di_box:
                if not 2 <= w2 - w1 <= 5:
                    bad(f'{b["file"]} {b["date"]}: deferred دی review is '
                        f'{w2-w1} week block(s) after its study box, expected 2–5')
            elif w2 - w1 != 1:
                bad(f'{b["file"]} {b["date"]}: review is {w2-w1} week block(s) after '
                    f'its study box ({first["date"]}), expected 1')
        s1, s2 = sheet_of.get(first['iso']), sheet_of.get(b['iso'])
        if s1 and s2 and s1 == s2:
            bad(f'{b["file"]} {b["date"]}: review is printed on the same sheet as its '
                f'study box ({first["date"]})')

    return finish(books)


def finish(books):
    print('=' * 80)
    print('BOOKS — read from the PDFs, never from the program')
    print(f'{"subject":<16}{"code":<9}{"pdf pages":>10}{"offset":>8}{"votes":>7}'
          f'{"ص range":>12}{"lessons":>9}')
    for s, b in books.items():
        m = BI.BOOK_INDEX[s]
        rng = f'1–{max(b["printed"])}'
        print(f'{s:<16}{m["code"]:<9}{b["doc"].page_count:>10}{b["offset"]:>8}'
              f'{b["votes"]:>7}{rng:>12}{len(m["units"]):>9}')
    print('=' * 80)
    print(f'problems: {len(problems)}   warnings: {len(warns)}')
    for p in problems:
        print('  PROBLEM ', p)
    for w in warns:
        print('  warn    ', w)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
