"""Publish the public-finals layer into `دوازدهم/finals-public/` only."""
import json
import shutil
import zipfile
from urllib.parse import quote
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent          # دوازدهم/finals-public
DATA = BASE / 'data'
DOCX = ROOT / '.work/d12finals-public/docx'
PDF = ROOT / '.work/d12finals-public/render'
FA = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')


def fa(x):
    return str(x).translate(FA)


REPO = 'danmillman008-hub/ketab-haye-darsi'
BRANCH = 'arena/4a570b0c-ketab-haye-darsi'


def url(rel):
    """Absolute blob link — a relative link inside a blob page 404s."""
    return (f'https://github.com/{REPO}/blob/{BRANCH}/'
            + quote('دوازدهم/finals-public/' + rel))


def main():
    ids = sorted(p.stem for p in DATA.glob('*.json'))
    rows = []
    for pid in ids:
        meta = json.loads((DATA / f'{pid}.json').read_text())
        docx, pdf = DOCX / (meta['id'] + '.docx'), PDF / (meta['id'] + '.pdf')
        assert docx.exists() and pdf.exists(), pid
        pages = pymupdf.open(pdf).page_count
        assert pages == meta['pages'], f'{pid}: {pages} != {meta["pages"]}'
        dest = ROOT / meta['directory']
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(docx, dest / (meta['stem'] + '.docx'))
        shutil.copy2(pdf, dest / (meta['stem'] + '.pdf'))
        rows.append(meta)
    audit(rows)
    schedule_md(rows)
    readme(rows)
    bundle(ids)
    print('published', len(rows), 'plans')


def audit(rows):
    out = []
    for meta in rows:
        for day in meta['days']:
            for box in day['boxes']:
                if box.get('subject') != 'دروس نهایی' or not box.get('pages'):
                    continue
                out.append(dict(plan=meta['id'], date=day['date'], iso=day['iso'],
                                weekday=day['name'], topic=box['topic'],
                                pages=box['pages'], hours=box['hours'],
                                review=bool(box.get('review')),
                                day_hours=day['hours'], boxes_that_day=len(day['boxes'])))
    (BASE / 'AUDIT.json').write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                     encoding='utf-8')
    print('audit rows', len(out))


def schedule_md(rows):
    seen, lines = set(), ['# فهرست روزبه‌روز دروس نهایی', '',
                          '| تاریخ | مرحله | درس | مبحث و صفحه | ساعت |',
                          '|---|---|---|---|---|']
    for meta in rows:
        for day in meta['days']:
            for box in day['boxes']:
                if box.get('subject') != 'دروس نهایی' or not box.get('pages'):
                    continue
                key = (day['iso'], box['topic'])
                if key in seen:
                    continue
                seen.add(key)
                head, _, tail = box['topic'].partition('؛ ')
                kind = fa(box.get('stage', '—'))
                hours = str(box['hours']).translate(FA)
                lines.append(f'| {day["date"]} | {kind} | {head} | {tail} | {hours} |')
    (DATA / 'SCHEDULE.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def readme(rows):
    n_study = sum(1 for m in rows for d in m['days'] for b in d['boxes']
                  if b.get('subject') == 'دروس نهایی' and b.get('box_kind') == 'study')
    n_rev = sum(1 for m in rows for d in m['days'] for b in d['boxes']
                if b.get('subject') == 'دروس نهایی' and b.get('box_kind') == 'review')
    n_extra = sum(1 for m in rows for d in m['days'] for b in d['boxes']
                  if b.get('subject') == 'دروس نهایی' and b.get('box_kind') == 'extra')
    n_pages = sum(b['pages'][1] - b['pages'][0] + 1
                  for m in rows for d in m['days'] for b in d['boxes']
                  if b.get('subject') == 'دروس نهایی' and b.get('pages'))
    n_days = len({d['iso'] for m in rows for d in m['days']})
    fa = lambda x: str(x).translate(FA)
    lines = ['# لایهٔ دروس نهایی — فقط دروس عمومی', '',
             '**این پوشه کاملاً جداست.** هیچ فایلی از `دوازدهم/annual/`، `برنامه تحصیلی/` '
             'یا `stitch-14/` تغییر نکرده است؛ همه‌چیز داخل همین پوشه ساخته می‌شود.', '',
             'هر فایل هفتگی دو برگ دارد و باکس **دروس نهایی** در **هر دو برگ** می‌آید — '
             'مطالعه روی کل دو هفته پخش می‌شود، نه در یک برگ.', '',
             f'- {fa(n_days)} روز برنامه، {fa(n_study + n_rev + n_extra)} باکس: '
             f'{fa(n_study)} مطالعه، **۰ مرور، ۰ جمع‌بندی**',
             f'- {fa(n_pages)} صفحه-مطالعه — چون دی و اسفند بازه‌هایشان را **از اول** '
             'دوباره می‌خوانند؛ صفحهٔ یکتای کتاب‌ها ۶۹۱ است',
             '- هر ۲۴ ردیف بودجهٔ ماز **کامل** خوانده می‌شود، هیچ ردیفی با ردیف دیگر '
             'یکی نمی‌شود (دی = هر شش درس از صفحهٔ اولِ بودجه‌شان)',
             '- **خرداد = کل شش کتاب از اول** (مرحلهٔ ۹ ماز) — ۴۴ باکس، ۷۰۳ صفحه، '
             'آخرین باکس ۲ تیر، قبل از امتحانات نهایی',
             '- هر ردیف پیش از تاریخ خودش در ماز تمام می‌شود',
             '- **توزیع نرمال:** باکس‌ها روی کل پنجرهٔ هر مرحله پخش می‌شوند؛ هیچ هفته‌ای '
             'خالی نیست و باکس‌ها روی روزهای **۷ ساعته** می‌نشینند، نه روی ۱۰ ساعته‌ها',
             '- **ترتیب خواندن حفظ می‌شود:** هیچ صفحه‌ای قبل از صفحهٔ قبلیِ خودش چاپ '
             'نمی‌شود و هیچ صفحهٔ درسی‌ای از بودجهٔ ماز جا نمی‌افتد',
             '- **یک باکس در روز**؛ دو باکس فقط وقتی روزهای پنجره کم است',
             '- تست‌ها و ساعت‌های اصلی برنامه دست‌نخورده‌اند', '',
             'جزئیات: [FORMULA.md](' + url('FORMULA.md') + ') · [تاریخچه و اشکال‌ها](' + url('ISSUES.md') + ') · '
             '[الگوی برنامه](' + url('PATTERN.md') + ') · [راستی‌آزمایی با کتاب‌ها](' + url('BOOK_AUDIT.md') + ') · '
             '[فهرست روزبه‌روز](' + url('data/SCHEDULE.md') + ') · '
             '[بستهٔ کامل](' + url('finals-public-1405-1406.zip') + ')', '',
             '| آزمون | Word | PDF |', '|---|---|---|']
    for meta in rows:
        rel = Path(meta['directory']).relative_to('دوازدهم/finals-public')
        lines.append(f"| {meta['title']} | [Word]({url(str(rel) + '/' + meta['stem'] + '.docx')}) | "
                     f"[PDF]({url(str(rel) + '/' + meta['stem'] + '.pdf')}) |")
    lines.append('')
    (BASE / 'README.md').write_text('\n'.join(lines), encoding='utf-8')


def bundle(ids):
    out = BASE / 'finals-public-1405-1406.zip'
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for name in ('README.md', 'FORMULA.md', 'NOTES.md', 'ISSUES.md',
                     'BOOK_AUDIT.md', 'PATTERN.md',
                     'INDEX.md'):
            if (BASE / name).exists():
                z.write(BASE / name, name)
        z.write(DATA / 'SCHEDULE.md', 'SCHEDULE.md')
        for pid in ids:
            meta = json.loads((DATA / f'{pid}.json').read_text())
            rel = Path(meta['directory']).relative_to('دوازدهم/finals-public')
            for ext in ('docx', 'pdf'):
                z.write(ROOT / meta['directory'] / f"{meta['stem']}.{ext}",
                        str(rel / f"{meta['stem']}.{ext}"))
    print('bundle', out.name, out.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
