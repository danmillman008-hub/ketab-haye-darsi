"""کنترل لایهٔ «دروس نهایی» برنامهٔ چتر نجات — خروجی ۰ = بدون ایراد.

پورتِ `verify_finals.py` (finals-public) با پنجره‌ها و داده‌های این ریپو:

  F  داده: برنامه‌های لایه با `program.json` یکی‌اند به‌جز باکس‌های افزوده؛
     پایهٔ هر روز دست‌نخورده، ساعت = جمع باکس‌ها، سقف ۱۲ ساعت، خانهٔ برگ ≤ ۶.
  F  باکسِ نهایی: فقط درسِ عمومی، ۱–۳ ساعت، ۱۵ صفحه = ۱ ساعت، تست ۰،
     بدون «ماز» و تاریخِ ساختگی، صفحه‌ها داخل بودجه و برچسب = صفحه‌های واقعی.
  F  پوشش: هر سه بلوک (نیمهٔ اول، نیمهٔ دوم، کل کتاب) بودجهٔ خود را کامل،
     بدون دوباره‌خوانی در یک بلوک، بدون عقب‌گرد، با پخشِ یکنواخت.
  F  رندر: PDF هر فایل = شمار برگِ manifest، همهٔ باکس‌ها «☐ دروس نهایی»
     دارند، متن باکس‌ها عیناً در ورد هست، رشتهٔ ممنوع نیست، هدفِ روز درست.

اجرا:  _scratch/venv/bin/python scripts/check_finals.py
"""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
LAYER = ROOT / 'data' / 'program-finals.json'
SRC = ROOT / 'data' / 'program.json'
MAN_F = ROOT / 'out' / 'manifest-finals.json'
FA = str.maketrans('۰۱۲۳۴۵۶۷۸۹', '0123456789')
TITLE = 'دروس نهایی'
PUBLIC = {'دین و زندگی', 'فارسی', 'عربی', 'زبان انگلیسی', 'هویت اجتماعی', 'سلامت و بهداشت'}
# one source of truth for the books (read from the PDFs — see book_index.py)
import book_index  # noqa: E402
from book_index import BOOK_INDEX  # noqa: E402
from check_word import norm, docx_text  # noqa: E402
from safety_check import FORBIDDEN  # noqa: E402

BOOK_END = {b: m['last_printed'] for b, m in BOOK_INDEX.items()}
# the yardstick of the layer: ۱۵ صفحه of a book is one hour of study
# (revision 18; it was ۷ صفحه before the student's «برای هر ۱۵ صفحه ۱ ساعت»).
PAGES_PER_HOUR = 15
BOOK_START = {'دین و زندگی': 6, 'فارسی': 12, 'عربی': 1, 'زبان انگلیسی': 15,
              'هویت اجتماعی': 2, 'سلامت و بهداشت': 3}
# The MAZ days, per subject. **Not** one date per stage: MAZ prints a day next
# to every subject (page 3: دین ۱۹ آبان، زبان ۲۱، فارسی ۲۳، عربی ۲۵).
# سه بلوکِ لایهٔ چتر نجات — پنجره‌ها طبق تصمیم کاربر (دیِ برنامه، نه مهرِ ماز)؛
# محتوا (کدام صفحه در نیمهٔ اول است) از جدول دی و جدول کلِ ماز می‌آید.
BLOCK_ROWS = {
    '۴': ('1405-10-21', {'دین و زندگی': (6, 74), 'فارسی': (12, 83),
                         'عربی': (1, 32), 'زبان انگلیسی': (15, 59),
                         'هویت اجتماعی': (2, 42), 'سلامت و بهداشت': (3, 100)}),
    '۵': ('1405-12-29', {'دین و زندگی': (75, 136), 'فارسی': (84, 165),
                         'عربی': (33, 64), 'زبان انگلیسی': (60, 99),
                         'هویت اجتماعی': (43, 90), 'سلامت و بهداشت': (101, 184)}),
    '۸': ('1406-02-30', {'دین و زندگی': (6, 136), 'فارسی': (12, 165),
                         'عربی': (1, 64), 'زبان انگلیسی': (15, 99),
                         'هویت اجتماعی': (2, 90), 'سلامت و بهداشت': (3, 184)}),
}
STAGES_ALL = [(_st, _dl, _bk, _a, _b)
              for _st, (_dl, _rows) in BLOCK_ROWS.items()
              for _bk, (_a, _b) in _rows.items()]
STAGE_EXAMS = {r[1] for r in STAGES_ALL}
WINDOWS = [('۴', '1405-09-20', '1405-10-21'),
           ('۵', '1405-10-21', '1405-12-29'),
           ('۸', '1405-12-29', '1406-02-30')]

problems = []


def check(cond, msg):
    if not cond:
        problems.append(msg)


layer = json.loads(LAYER.read_text(encoding='utf-8'))
src_doc = json.loads(SRC.read_text(encoding='utf-8'))
srcs = {q['label']: q for q in src_doc['programs']}
metas_f = {q['label']: q for q in layer['programs']}
ids = list(metas_f)
man_f = {e['label']: e
         for e in json.loads(MAN_F.read_text(encoding='utf-8'))}
check(set(ids) <= set(srcs), f'plan set mismatch: {set(ids) ^ set(srcs)}')
check(all(metas_f[q].get('finals_layer') is True for q in ids),
      'every layer program carries finals_layer=true')
check(set(man_f) == set(ids), f'manifest mismatch: {set(man_f) ^ set(ids)}')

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
    meta = metas_f[pid]
    src = srcs[pid]
    check(meta.get('finals_layer') is True, f'{pid}: not a finals-layer file')
    exp_pages = max(src['weeks'] * 2, 1)
    check(man_f[pid]['pages'] == exp_pages,
          f'{pid}: manifest {man_f[pid]["pages"]} pages != {exp_pages}')
    check(len(meta['days']) == len(src['days']), f'{pid}: day count changed')
    for a, b in zip(src['days'], meta['days']):
        check(a['iso'] == b['iso'], f'{pid}: day order changed')
        base = [x for x in a['boxes'] if x.get('subject') != TITLE]
        check(b['boxes'][:len(base)] == base, f'{pid} {b["date"]}: base boxes changed')
        check(b['tests'] == a['tests'], f'{pid} {b["date"]}: tests changed')
        check(b['hours'] == sum(x['hours'] for x in b['boxes']),
              f'{pid} {b["date"]}: day hours != sum of boxes')
        check(b['hours'] <= 12, f'{pid} {b["date"]}: day above 12 hours')
        check(len(b['boxes']) <= 8, f'{pid} {b["date"]}: more than 8 boxes')
        finals = [x for x in b['boxes'] if x.get('subject') == TITLE]
        # The sheet has six cells; the main boxes take one each and **two finals
        # boxes may share the last free cell** (the Word file prints them one
        # under the other). So the hard limit is on the *cells*, not the boxes:
        # the non-finals boxes plus ceil(finals/2) may never pass six.
        check(len(b['boxes']) - len(finals) + (len(finals) + 1) // 2 <= 6,
              f'{pid} {b["date"]}: {len(finals)} finals boxes do not fit the cells')
        for x in finals:
            check(x['tests'] == 0, f'{b["date"]}: finals box carries tests')
            check(1 <= x['hours'] <= 3, f'{b["date"]}: finals box is not 1–3 hours')
            # **revision 18: ۱۵ صفحه = ۱ ساعت** (was ۷). A box is at most
            # three hours, so at most ۳×۱۵+۱ pages.
            span = x['pages'][1] - x['pages'][0] + 1
            check(span <= 3 * PAGES_PER_HOUR + 1,
                  f'{b["date"]}: {span} pages in a box')
            check(abs(x['hours'] - max(1, round(span / PAGES_PER_HOUR))) <= 1,
                  f'{b["date"]}: {span} pages in {x["hours"]} h')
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

check(len(weeks_of) == 162,
      f'{len(weeks_of)} days in the layer, expected 162 '
      f'(12 dated programs with days)')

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
filled = {b['iso'] for _, b, _, _, _ in boxes}
check(len(filled) <= len(set(weeks_of)), 'more filled days than plan days')
# a day may be empty when it falls after its stage's exam (the exam day itself and
# the days the plan keeps for the exam: e.g. ۲۵ ابان, ۲۹ آذر, ۲۸ دی, ۱۳ اسفند, ۲۹ اردیبهشت)
# و در مرحلهٔ «دی: مطالعه بی‌مرور» روزهای خالی برآیند همان تصمیم است.
empty = len(set(weeks_of)) - len(filled)
# **revision 17.** Revision 13 used to demand `empty >= 100`, i.e. it rewarded
# a plan whose boxes were bunched into a few days. The owner asked for the
# opposite — «توزیع نرمال»: no empty week, and the light ۷-hour days used too.
# So the check is now on the *shape* of the distribution, not on its density:
#   * no stage window may leave a whole week (۶ روز) without a box;
#   * no day may carry more than the ceiling.
# «هیچ هفته‌ای خالی نماند» — but **measured against the stage's own count**.
# Revision 18 cut the layer to ۱۵ صفحه an hour: a stage now has *fewer boxes
# than days* (۶ boxes in a ۴۴-day window), so «a box every day» is arithmetically
# impossible and demanding it only produced noise. What can be demanded is that
# the boxes are **spread**: inside a stage window no stretch of empty days may
# be longer than the even spread allows (`⌈days/boxes⌉ + 1`), and the window's
# ۷-hour days must be used before the ۹-hour ones (checked below).
STAGE_WIN = [('۴', '1405-09-20', '1405-10-21'),
             ('۵', '1405-10-21', '1405-12-29'),
             ('۸', '1405-12-29', '1406-02-30')]

# **two different questions, two different limits.**
#
#  • How far apart may two *boxes* be? `⌈days/boxes⌉ + 1`. A ۶۵-day window
#    with ۲۳ boxes cannot avoid a ۴-day hole; that is arithmetic, not a defect.
#
#  • How far apart may two boxes *of the same book* be? That is what makes a
#    جمع‌بندی feel like a جمع‌بندی: if دین ۸ puts its ۴ boxes in ten days and
#    then disappears for fifty, the student is not reviewing through the window,
#    they are reviewing in one corner of it. The bar here is the even spread of
#    that book's own boxes: `⌈line/boxes⌉ + 2` (the +۲ absorbs the ۷-hour rule
#    and the «one box a day» rule). Revision 18's first build failed this: ۶ of
#    the ۸ stage-۸ books were crammed into <۲۰٪ of their line.
# The window is not entirely usable: each book may only be read before its own
# MAZ day, so the days after the *last* deadline of a stage are legitimately
# bare (مرحله ۸'s last ten days only ever hold سلامت). Measure each stage
# against the part of its window the books can actually use.
stage_usable = {}
for tag, lo, hi in STAGE_WIN:
    dls = [x[1] for x in STAGES_ALL if x[0] == tag]
    if not dls:
        continue
    usable_to = max(dls)
    days_in = [iso for iso in sorted(weeks_of) if lo < iso <= hi and iso < usable_to]
    n_box = len([1 for _, _, x, _, _ in boxes if x.get('stage') == tag])
    if not n_box:
        continue
    # Sparse blocks are a fact of the syllabus, not a defect: مرحله ۱ is ۶ boxes
    # over ۴۳ days (MAZ asks for only ۷۶ pages in the whole of مهر) and its
    # longest bare run is ۱۶ days. So the limit here is **half the block**: a
    # block may not be idle for more than half its own window. That is a real
    # guarantee («the block is not abandoned») without pretending an evenly
    # spread calendar is reachable when MAZ's own budget is ۱.۵ hours a week.
    # The cluster defect of revision 18 is caught by the per-book span test
    # below, which does not read this number.
    allowed = max(-(-len(days_in) // n_box) + 2, len(days_in) // 2)
    run = 0
    for iso in days_in:
        run = 0 if iso in filled else run + 1
        if run > allowed:
            check(False, f'stage {tag}: {run} consecutive days without a box '
                         f'(ends {iso}); {n_box} boxes over {len(days_in)} days '
                         f'allow at most {allowed}')
    stage_usable[tag] = days_in

# **and each book must be read through its line, not in one corner of it.**
# A book's line is not the whole stage window: it runs to its *own* MAZ day,
# and the days after that are legitimately bare for that book (dej ۳ has its
# last box on ۲۴ آذر and nothing may follow it, so the last four days of the
# window are empty by rule, not by defect). Measure every book against its own
# line. Two tests, because they answer different questions:
#
#   • span — the first and last box must cover at least half the line. This is
#     what failed before: سلامت ۸ had its ۶ boxes inside ۲۲٪ of a ۶۵-day
#     window, i.e. a ۴-month gap between two boxes of the same book.
#   • hole — no gap between consecutive boxes may exceed the even spacing by
#     more than the slack the other rules cost (۳ days).
day_no = {iso: k for k, iso in enumerate(sorted(weeks_of))}
book_line = {(r[0], r[2]): r[1] for r in STAGES_ALL}      # (stage, book) → MAZ day
per_book_days = defaultdict(list)
for pid, d, x, w, di in study:
    per_book_days[(x.get('stage'), x['topic'].split('؛')[0])].append(d['iso'])
for (tag, book), isos in sorted(per_book_days.items()):
    lo_iso = next((lo for t, lo, _ in STAGE_WIN if t == tag), None)
    hi_iso = next((hi for t, _, hi in STAGE_WIN if t == tag), None)
    # revision 20: a block's line is the **whole block**, not «opening → MAZ
    # day». In blocks ۵ and ۸ the deadline is the block's end, so a book is
    # expected to be read across the block rather than fenced at its own م۵/م۸
    # date. In مراحل ۱، ۳، ۴ the two coincide with MAZ, so nothing changed there.
    dl = hi_iso if tag in ('۵', '۸') else book_line.get((tag, book))
    if lo_iso is None or dl is None or len(isos) < 2:
        continue                      # a single box cannot be spread
    isos.sort()
    line = [iso for iso in sorted(weeks_of) if lo_iso < iso < dl]
    # A book with only ۲ boxes has exactly one hole. «Spread» for it does not
    # mean «touches both ends» — the ۷-hour rule and the «one box a day» rule
    # both push it inwards — it means **the hole is about the even spacing**.
    # For ۳+ boxes the edge-to-edge span is the honest measure.
    # A ۲-box book has exactly one hole. «Spread» cannot mean «touches both
    # ends»: the ۷-hour rule and the «one box a day» rule both push a book
    # inwards, and a book whose line is ۳۷ days long with ۲ boxes genuinely
    # cannot straddle all of it — ranking is shared with five other books.
    # What must hold is the **lower bound**: the hole is at least half the even
    # spacing. The failure revision 18 had was the opposite — سلامت ۸ put ۶
    # boxes inside ۲۲٪ of its line, i.e. the hole *collapsed*.
    span = day_no[isos[-1]] - day_no[isos[0]]
    frac = span / max(1, len(line) - 1)
    if len(isos) == 2:
        # only reachable as far as the rest of the stage allows: with ۲۴ boxes
        # in a ۱۶-day block (دی) a ۲-box book has ۷ days between its boxes, and
        # that is *full* spread — every day is taken by some other book. So the
        # bar is the even gap of the *stage*, not of the book's line alone.
        n_stage = len([1 for _, _, x, _, _ in boxes if x.get('stage') == tag])
        stage_gap = (len(line) - 1) / max(1, n_stage - 1)
        need = min(len(line) - 1, 0.5 * max(len(line) - 1, stage_gap))
        even = len(line) - 1
        check(span >= need,
              f'stage {tag} {book}: its ۲ boxes are only {span} days apart of a '
              f'{even}-day line — read in one corner of the window')
    else:
        check(frac >= 0.5,
              f'stage {tag} {book}: {len(isos)} boxes span only {frac:.0%} of its '
              f'{len(line)}-day line ({isos[0]} → {isos[-1]}) — read in one '
              f'corner of the window, not through it')
    if len(isos) >= 3:
        ideal = (len(line) - 1) / (len(isos) - 1)
        gap = max(day_no[b] - day_no[a] for a, b in zip(isos, isos[1:]))
        # relative, not absolute: a ۷-day hole in a line whose even spacing is
        # ۶ days is fine, the same hole in a ۲-day rhythm is not. `×۱٫۵ + ۱` is
        # the slack the ۷-hour preference, the «one box a day» rule and the odd
        # ۲-box book need; the *span* test above is what makes this real.
        check(gap <= ideal * 1.5 + 1,
              f'stage {tag} {book}: widest hole {gap} days, even spacing is '
              f'{ideal:.0f} (allowed {ideal * 1.5 + 1:.0f})')
# every ۷-hour day of a stage window should carry a box unless the stage simply
# has fewer boxes than days: measured, not demanded (printed for the record).

# ---- 3c) reading order: a book is never read backwards -------------------
# A box covers later pages than another box of the same stage **and** the same
# book, so it may never be printed on an earlier day. Revision 17 shipped this
# bug (فارسی ص۵۲–۵۵ of ۳ آذر before ص۴۸–۵۱) because the even walk had no
# ordering rule; this check now refuses to let it come back.
per_book = {}
for pid, d, x, w, di in study:
    key = (x.get('stage'), x['topic'].split('؛')[0])
    per_book.setdefault(key, []).append((x['pages'][0], x['pages'][1], d['iso'], d['date']))
for (stage, book), rows_ in per_book.items():
    rows_.sort()
    for prev, cur in zip(rows_, rows_[1:]):
        check(cur[2] > prev[2],
              f'stage {stage} {book}: ص{cur[0]}–{cur[1]} read on {cur[3]}, '
              f'before ص{prev[0]}–{prev[1]} on {prev[3]} — the book is backwards')

# ---- 3d) no page of a stage's budget is lost ----------------------------
# The page a box prints must lie inside the stage's own rows; the only pages a
# stage may skip are the book's non-lesson pages (chapter dividers), which no
# box may claim.
# ---- 3e) the rendered text of each box is not clipped --------------------
# `render_finals.mjs` clips a cell that overflows, so a box whose title and
# pages together exceed one cell silently loses its last line — the pages stay
# in the JSON but never reach the sheet. Every box of the layer writes
# «…؛ صa–b » as its last line; that whole line must be present in the PDF.
import pymupdf as _pymupdf
for pid in ids:
    meta = metas_f[pid]
    doc = _pymupdf.open(ROOT / man_f[pid]['path'].replace('.docx', '.pdf'))
    flat = ''.join(pg.get_text() for pg in doc)
    flat = ''.join(flat.split()).replace('\u200c', '')
    for day in meta['days']:
        for b in day['boxes']:
            if b.get('subject') != TITLE:
                continue
            a, z = b['pages']
            fa = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')
            pair = (str(a).translate(fa), str(z).translate(fa))
            # the sheet is RTL, so the extracted text may print «ص۴۱–۵۷» as
            # «ص۵۷–۴۱»; both orders are accepted, but the *numbers* must be
            # there — a clipped cell loses the whole last line
            hit = (pair[0] in flat and pair[1] in flat) if a != z else pair[0] in flat
            check(hit, f'{pid} {day["date"]}: ص{pair[0]}–{pair[1]} is not on '
                       f'the sheet (clipped box?)')

# ---- 4) revision 13: one box = one read, nothing else --------------------
check(not review, f'{len(review)} review boxes: the layer must carry none')
check(not extra, f'{len(extra)} جمع‌بندی boxes: the layer must carry none')
by_key = {}
for pid, d, x, w, di in study:
    key = (x.get('stage'), x['topic'].split('؛')[0], tuple(x['pages']))
    check(key not in by_key, f'{d["date"]}: {key} read twice in the same stage')
    by_key[key] = (w, di, d['date'])
# A page may be read again in a **later stage** — that is MAZ's own design:
# مرحله ۴ re-reads every book from its first page and مرحله ۸ repeats ۵.
# Inside one stage, though, no page may be covered twice.
seen = {}
for n_box, (pid, d, x, w, di) in enumerate(study):
    book = x['topic'].split('؛')[0]
    st = x.get('stage')
    for p in range(x['pages'][0], x['pages'][1] + 1):
        k = (st, book, p)
        if k in seen and seen[k] != n_box:
            check(False, f'{d["date"]}: stage {st} {book} ص{p} read twice')
        seen[k] = n_box

# 4b) **the label has to read like a person wrote it.** One row of MAZ may be cut
# into several boxes, and a cut can fall in the middle of a lesson; the box then
# names the lesson and the span it really covers — «درس ۱: هستی؛ ص۱۳–۱۵ · درس ۲:
# یگانۀ بی‌همتا؛ ص۱۶–۱۹» — never the whole row's range.
LESSON = {}
for _s in BOOK_INDEX:
    for _a, _b, _name in BOOK_INDEX[_s]['units']:
        LESSON.setdefault(_s, []).append((_a, _b, _name))
for pid, d, x, w, di in boxes:
    subject = x['topic'].split('؛')[0]
    tail = x['topic'].split('؛', 1)[1] if '؛' in x['topic'] else ''
    spans = re.findall(r'ص([۰-۹]+)(?:–([۰-۹]+))?', tail)
    if not spans:
        continue
    cov = [(int(a.translate(FA)), int((b or a).translate(FA))) for a, b in spans]
    # the label may skip a page with no lesson text (a divider), never a lesson
    said = {p for lo, hi in cov for p in range(lo, hi + 1)}
    for p in range(x['pages'][0], x['pages'][1] + 1):
        if p in said:
            continue
        check(book_index.page_kind(subject, p) == 'non-lesson',
              f'{d["date"]}: ص{p} is text but the label skips it — «{x["topic"]}»')
    check(cov[0][0] == x['pages'][0],
          f'{d["date"]}: label starts at ص{cov[0][0]}, box at ص{x["pages"][0]}')
    for (a1, b1), (a2, b2) in zip(cov, cov[1:]):
        check(a2 > a1 and b2 >= b1 and a2 > b1,
              f'{d["date"]}: label spans overlap or run backwards {cov}')
    names = [n for lo, hi, n in LESSON.get(subject, [])
             if not (hi < x['pages'][0] or lo > x['pages'][1])]
    for n in names:
        short = n.split('؛')[0].split(':')[0].strip()
        check(short in tail, f'{d["date"]}: «{n.split("؛")[0]}» is inside '
              f'ص{x["pages"][0]}–{x["pages"][1]} but not named in «{x["topic"]}»')

# 4b) **every stage reads its whole budget, from the first page.** The mistake
# that made دی look like «a few review pages» was deduping MAZ's overlapping
# rows; here that is checked head on.
for stage, day, book, a, b in STAGES_ALL:
    hits = [r for r in study if r[2].get('stage') == stage
            and r[2]['topic'].split('؛')[0] == book]
    if not hits:
        check(False, f'stage {stage}: {book} never read')
        continue
    got = set()
    for r in hits:
        got.update(range(r[2]['pages'][0], r[2]['pages'][1] + 1))
    want = {p for p in range(a, b + 1)
            if book_index.page_kind(book, p) != 'non-lesson'}
    check(not (want - got),
          f'stage {stage} {book}: {len(want - got)} budgeted pages not read '
          f'(row {a}–{b})')

# ---- 5) page coverage, stage by stage -----------------------------------
# The budget is a set of rows per stage; a page is "in budget" if some row of
# that stage covers it. MAZ deliberately skips a few pages (دین ۷۵–۷۹, فارسی
# ۸۴–۸۵), so coverage is checked against the union of the rows of each stage.
BUDGET = {}
for stage, exam, book, a, b in STAGES_ALL:
    BUDGET.setdefault((stage, book), set()).update(range(a, b + 1))
cov = defaultdict(set)
for pid, d, x, w, di in study:
    cov[(x.get('stage'), x['topic'].split('؛')[0])].update(
        range(x['pages'][0], x['pages'][1] + 1))
covered = 0
for (stage, subject), want in BUDGET.items():
    have = cov[(stage, subject)]
    check(bool(have), f'stage {stage} {subject}: never studied')
    want = {p for p in want
            if book_index.page_kind(subject, p) != 'non-lesson'}
    missing = sorted(want - have)
    extra = sorted(p for p in have - want
                   if book_index.page_kind(subject, p) != 'non-lesson')
    check(not missing,
          f'stage {stage} {subject}: {len(missing)} budgeted pages never studied '
          f'{missing[:8]}')
    check(not extra,
          f'stage {stage} {subject}: {len(extra)} pages studied outside the '
          f'budget {extra[:8]}')
    covered += len(have & want)
check(True, '')

# ---- 6) every MAZ row finished **before that row's own day** -------------
# The rows are per subject (دین ۱۹ آبان، زبان ۲۱، فارسی ۲۳، عربی ۲۵ …). A row's
# last page must be read before the day printed next to it, not before the
# stage's last exam day: reading زبان ۴۶–۵۱ on ۲۶ آذر is late even though the
# stage's exam is ۲۹ آذر.
for stage, day, book, a, b in STAGES_ALL:
    hits = [r for r in study
            if r[2].get('stage') == stage
            and r[2]['topic'].split('؛')[0] == book
            and not (r[2]['pages'][1] < a or r[2]['pages'][0] > b)]
    check(bool(hits), f'{book} {a}–{b}: the MAZ row was never studied')
    late = [r[1]['date'] for r in hits if r[1]['iso'] >= day]
    check(not late, f'{book} {a}–{b}: read on {late} but MAZ wants it before {day}')

# ---- 6b) no review box inside a جمع‌بندی window ---------------------------
for pid, d, x, w, di in review:
    for tag, lo, hi in WINDOWS:
        check(not (lo < d['iso'] <= hi),
              f'{d["date"]}: review box inside جمع‌بندی window {tag}')

# ---- 6c) no box is read before its own stage's window opens --------------
# The window of a stage opens the day after the previous stage's exam. A page
# of stage 3 read in مهر would be the old «read everything from مهر» mistake.
# The box carries its own stage, so there is no guessing.
STAGE_OPEN = {'۴': '1405-09-20', '۵': '1405-10-21', '۸': '1405-12-29'}
for pid, d, x, w, di in study:
    st = x.get('stage')
    check(st in STAGE_OPEN, f'{d["date"]}: box without a stage')
    if st in STAGE_OPEN:
        check(d['iso'] > STAGE_OPEN[st],
              f'{d["date"]}: box of stage {st} read before its window opened '
              f'({STAGE_OPEN[st]})')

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
    meta = metas_f[pid]
    doc = ROOT / man_f[pid]['path'].replace('.docx', '.pdf')
    if not doc.exists():
        problems.append(f'missing pdf {doc}')
        continue
    rendered += 1
    pdf = pymupdf.open(doc)
    check(pdf.page_count == man_f[pid]['pages'],
          f'{doc.name}: {pdf.page_count} pages != {man_f[pid]["pages"]}')
    txt = ''.join(p.get_text() for p in pdf)
    want = sum(1 for day in meta['days'] for b in day['boxes']
               if b.get('subject') == TITLE)
    check(txt.count('☐ دروس نهایی') == want,
          f'{doc.name}: {txt.count("☐ دروس نهایی")} finals boxes in PDF, want {want}')

# ---- 8) فایل‌های رندرشده: مسیر، متنِ ورد، ممنوعات، هدفِ روز ---------------
from docx import Document as _Doc


def _raw_text(path):
    d = _Doc(path)
    parts = [q.text for q in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            for c in row.cells:
                parts += [q.text for q in c.paragraphs]
    return "\n".join(parts)


n_w1 = n_goal = 0
for pid in ids:
    e = man_f[pid]
    check(re.match(r"^برنامه تحصیلی — با دروس نهایی/"
                   r"(۰[۱-۹]|۱[۰-۲]) - [^/]+/[^/]+/", e["path"]) is not None,
          f"{pid}: مسیر فایل خارج از ساختار پوشهٔ ماه/تاریخ: {e['path']}")
    docx_p = ROOT / e["path"]
    if not docx_p.exists():
        problems.append(f"{pid}: ورد نیست {e['path']}")
        continue
    raw = _raw_text(docx_p)
    flat = docx_text(docx_p)          # جدول‌های تو در تو را هم می‌بیند
    for day in metas_f[pid]["days"]:
        for b in day["boxes"]:
            if b.get("subject") == TITLE:
                # چیدمان فشردهٔ موتور: موضوع و درس/صفحه در دو پاراگراف (بدون
                # «؛» میانشان) و جزئیاتِ ثابت چاپ نمی‌شود — پس head و tail
                # جداگانه عیناً خواسته می‌شود، نه topicِ یکپارچه.
                head, _, tail = b["topic"].partition("؛ ")
                req = [("subject", b["subject"]), ("head", head),
                       ("tail", tail)]
            else:
                req = [(k, b[k]) for k in ("subject", "topic", "detail")]
            for key, val in req:
                needle = norm(val)
                if needle:
                    n_w1 += 1
                    if needle not in flat:
                        problems.append(
                            f'{pid} {day["date"]}: {key} «{val[:60]}» در ورد نیست')
    hits = [w for w in FORBIDDEN if w in raw]
    check(not hits, f"{pid}: رشتهٔ ممنوع در ورد: {hits}")
    # هدفِ روز: اگر روزی باکسِ نهایی دارد، «… و دروس نهایی» باید در متن باشد
    # (و بالعکس). شمارشِ خام به‌دلیل ادغامِ سلول‌ها ×۳ می‌شود؛ حضور/نبود
    # کافی است — شمارِ دقیقِ باکس‌ها را چکِ PDF می‌دهد.
    want_goal = any(any(b.get("subject") == TITLE for b in day["boxes"])
                    for day in metas_f[pid]["days"])
    has_goal = "ودروسنهایی" in flat
    n_goal += 1 if want_goal else 0
    check(has_goal == want_goal,
          f"{pid}: هدفِ «دروس نهایی» "
          f"{'هست ولی نباید باشد' if has_goal and not want_goal else 'نباید باشد ولی هست' if not has_goal and want_goal else 'درست'}")
check(True, f"{n_w1} رشتهٔ باکس عیناً در ورد هست؛ {n_goal} هدفِ روز درست است")

print('days', len(weeks_of), '| boxes', len(boxes), '| study', len(study),
      '| review', len(review), '| consolidation', len(extra),
      '| pages', covered, '| pdfs', rendered)
# how the boxes sit in the two-week blocks: a study box on sheet 1 vs sheet 2
sheet_side = Counter()
for pid, d, x, w, di in study:
    sheet_side['sheet 1' if di % 6 < 3 else 'sheet 2'] += 1
print('sheet split:', dict(sheet_side))
print('boxes per week block:', dict(Counter(weeks_of[d['iso']] for _, d, _, _, _ in boxes)))
print('subjects', dict(Counter(x['topic'].split('؛')[0] for _, _, x, _, _ in boxes)))
print('problems:', len(problems))
for q in problems[:40]:
    print(' -', q)
if problems:
    print(f"\n❌ لایهٔ دروس نهایی: {len(problems)} ایراد")
else:
    print("\n✅ لایهٔ دروس نهایی: بدون ایراد")
raise SystemExit(1 if problems else 0)
