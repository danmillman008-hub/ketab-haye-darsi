"""Build `INDEX.md` — the one-page index of the finals layer.

Absolute GitHub links (a relative link in a blob page 404s on GitHub), with the
path URL-encoded so Persian folder names survive.
"""
import json
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent
DATA = BASE / 'data'
REPO = 'danmillman008-hub/ketab-haye-darsi'
BRANCH = 'arena/4a570b0c-ketab-haye-darsi'
FA = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')


def fa(x):
    return str(x).translate(FA)


def url(rel):
    return (f'https://github.com/{REPO}/blob/{BRANCH}/'
            + quote('دوازدهم/finals-public/' + rel))


def tree(rel=''):
    """A folder link — a `blob` URL on a directory 404s on GitHub."""
    return (f'https://github.com/{REPO}/tree/{BRANCH}/'
            + quote('دوازدهم/finals-public/' + rel))


def main():
    ids = sorted(p.stem for p in DATA.glob('*.json'))
    metas = [json.loads((DATA / f'{i}.json').read_text()) for i in ids]
    rows = [d for m in metas for d in m['days']]
    boxes = [(d, b) for d in rows for b in d['boxes']
             if b.get('subject') == 'دروس نهایی' and b.get('pages')]
    n_study = sum(1 for _, b in boxes if b.get('box_kind') == 'study')
    n_pages = sum(b['pages'][1] - b['pages'][0] + 1 for _, b in boxes)
    n_days = len({d['iso'] for d, _ in boxes})
    per_day = {}
    for d, _ in boxes:
        per_day[d['iso']] = per_day.get(d['iso'], 0) + 1
    two = sum(1 for v in per_day.values() if v == 2)

    by_month = {}
    for d, b in boxes:
        by_month.setdefault(d['iso'][:7], []).append(b)
    months = [('1405-07', 'مهر'), ('1405-08', 'آبان'), ('1405-09', 'آذر'),
              ('1405-10', 'دی'), ('1405-11', 'بهمن'), ('1405-12', 'اسفند'),
              ('1406-01', 'فروردین'), ('1406-02', 'اردیبهشت'),
              ('1406-03', 'خرداد'), ('1406-04', 'تیر')]
    subj = ['دین و زندگی', 'فارسی', 'عربی', 'زبان انگلیسی',
            'هویت اجتماعی', 'سلامت و بهداشت']

    out = ['# فهرست کل سال — لایهٔ دروس نهایی (۱۴۰۵–۱۴۰۶)', '',
           f'{fa(len(metas))} فایل هفتگی، فهرست روزبه‌روز، و توضیح الگو.', '',
           '| چه چیزی | لینک |', '|---|---|',
           f'| **کل سال در یک فایل (زیپ، {fa(45)} فایل)** | '
           f'[دانلود]({url("finals-public-1405-1406.zip")}) |',
           f'| **فهرست روزبه‌روز — {fa(len(boxes))} باکس، کل سال** | '
           f'[SCHEDULE.md]({url("data/SCHEDULE.md")}) |',
           f'| **الگوی برنامه (ماه‌به‌ماه، پنجره‌ها، اعداد)** | '
           f'[PATTERN.md]({url("PATTERN.md")}) |',
           f'| **همهٔ فایل‌ها در یک پوشه** | [مرور پوشه]({tree()}) |',
           f'| **اشکال هر نسخه و تاریخچه** | [ISSUES.md]({url("ISSUES.md")}) |',
           f'| **راستی‌آزمایی با شش کتاب درسی** | '
           f'[BOOK_AUDIT.md]({url("BOOK_AUDIT.md")}) |',
           f'| **فرمول و قاعده‌ها** | [FORMULA.md]({url("FORMULA.md")}) |',
           '', '---', '',
           f'## {fa(len(metas))} فایل هفتگی — به ترتیب سال', '',
           'هر فایل PDF و Word دارد. PDF را برای پرینت بردارید.', '',
           '| تاریخ آزمون | PDF | Word |', '|---|---|---|']
    for m in metas:
        rel = str(Path(m['directory']).relative_to('دوازدهم/finals-public'))
        out.append(f"| {m['title'].replace('برنامه آزمون ', '').split(' —')[0]} "
                   f"| [PDF]({url(rel + '/' + m['stem'] + '.pdf')}) "
                   f"| [Word]({url(rel + '/' + m['stem'] + '.docx')}) |")

    out += ['', '---', '', '## ساختار سال', '',
            '| ماه | فایل | درس | باکس مطالعه | صفحه |', '|---|---|---|---|---|']
    for iso, name in months:
        bs = by_month.get(iso, [])
        files = [m['title'].replace('برنامه آزمون ', '').split(' —')[0]
                 for m in metas
                 if any(d['iso'][:7] == iso for d in m['days'])]
        out.append(f'| {name} | {"، ".join(files) or "—"} '
                   f'| {fa(len({b["topic"].split("؛")[0] for b in bs}))} '
                   f'| {fa(len(bs))} '
                   f'| {fa(sum(b["pages"][1] - b["pages"][0] + 1 for b in bs))} |')

    out += ['', '**خرداد پرمطالعه‌ترین ماه سال است** — «دیِ دوم» است با کل شش کتاب'
            ' به‌جای نیمهٔ اول. کار در **۲ تیر** تمام می‌شود.', '',
            '## اعداد کل سال', '',
            '| شاخص | مقدار |', '|---|---|',
            f'| روز | {fa(len(rows))} |',
            f'| روز دارای باکس دروس نهایی | {fa(n_days)} '
            f'({fa(n_days - two)} یک‌باکسی، {fa(two)} دو‌باکسی) |',
            f'| باکس مطالعه | **{fa(n_study)}** |',
            '| باکس مرور | **۰** |',
            '| باکس جمع‌بندی | **۰** |',
            f'| صفحه-مطالعه | {fa(f"{n_pages:,}").replace(",", "٬")} (دی، اسفند و خرداد دوباره خوانده '
            'می‌شوند؛ صفحهٔ یکتای کتاب‌ها ۶۹۱) |',
            f'| ردیف‌های بودجهٔ ماز | {fa(24)} ردیف، هر ردیف تاریخ خودش |',
            '| ساختار | **پنج بلوک:** مهر–آذر طبق ماز · دی = نیمهٔ اول · '
            'بهمن–اسفند = نیمهٔ دوم · فروردین–اردیبهشت = کل کتاب · خرداد = کل کتاب (دیِ دوم) |',
            '| بلوک ۹ (خرداد) | کل شش کتاب، ۱ خرداد – ۳۱ خرداد (۴۵ باکس) |',
            '| تعداد خواندن هر صفحه | **۳ بار** (۴ یا ۵ بار برای صفحه‌های مهر/آذر) |',
            '| سقف روز | **۱۲ ساعت** — سنگین‌ترین روز ۱۰ ساعت |',
            '| ساعت هر باکس | **۱۵ صفحه = ۱ ساعت**؛ همهٔ ۱۵۷ باکس ۱ ساعته |', '',
            '## شش کتاب', '',
            '| درس | صفحه | باکس مطالعه |', '|---|---|---|']
    for s in subj:
        bs = [b for _, b in boxes if b['topic'].split('؛')[0] == s]
        out.append(f'| {s} | {fa(sum(b["pages"][1] - b["pages"][0] + 1 for b in bs))} '
                   f'| {fa(len(bs))} |')
    out.append('')
    (BASE / 'INDEX.md').write_text('\n'.join(out), encoding='utf-8')
    print('INDEX.md written', len(out), 'lines')


if __name__ == '__main__':
    main()
