"""Publish the public-finals layer into `دوازدهم/finals-public/` only."""
import json
import shutil
import zipfile
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent          # دوازدهم/finals-public
DATA = BASE / 'data'
DOCX = ROOT / '.work/d12finals-public/docx'
PDF = ROOT / '.work/d12finals-public/render'
FA = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')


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
                          '| تاریخ | نوع | درس | مبحث و صفحه | ساعت |',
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
                kind = 'مرور' if box.get('review') else 'مطالعه'
                head = head.replace('مرور ', '')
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
    n_days = len({d['iso'] for m in rows for d in m['days']})
    fa = lambda x: str(x).translate(FA)
    lines = ['# لایهٔ دروس نهایی — فقط دروس عمومی', '',
             '**این پوشه کاملاً جداست.** هیچ فایلی از `دوازدهم/annual/`، `برنامه تحصیلی/` '
             'یا `stitch-14/` تغییر نکرده است؛ همه‌چیز داخل همین پوشه ساخته می‌شود.', '',
             'این برنامه **برای دانش‌آموز دوازدهم** است، ولی هر فایلِ هفتگی دو هفته دارد: '
             'هفتهٔ اول درس‌های دوازدهم و هفتهٔ دوم مرور پایهٔ دهم/یازدهم. بنابراین باکس '
             '**دروس نهایی** در **هر دو هفته** می‌آید: هر بازهٔ صفحه در یک هفته «مطالعه» '
             'می‌شود و **هفتهٔ بعد** همان بازه «مرور» می‌شود.', '',
             f'- {fa(n_days)} روز برنامه، {fa(n_study + n_rev + n_extra)} باکس: '
             f'{fa(n_study)} مطالعه + {fa(n_rev)} مرور هفتهٔ بعد + {fa(n_extra)} جمع‌بندی',
             '- ۶۹۷ صفحه — اتحاد همهٔ ردیف‌های بودجهٔ ماز؛ هر صفحه یک بار خوانده می‌شود',
             '- هر مرحله **فقط داخل پنجرهٔ خودش** خوانده می‌شود (دی = هر شش درس عمومی)',
             '- یک باکس در روز؛ ساعت روز هرگز از ۱۰ و تعداد باکس‌ها از ۶ بیشتر نمی‌شود',
             '- فاصلهٔ مطالعه تا مرور همیشه همان هفتهٔ بعد است (۶ روزِ مطالعه، ۷ روز تقویمی)',
             '- تست‌ها و ساعت‌های اصلی برنامه دست‌نخورده‌اند',
             '', 'جزئیات: [FORMULA.md](FORMULA.md) · [تاریخچه و اشکال‌ها](ISSUES.md) · '
             '[الگوی برنامه](PATTERN.md) · [راستی‌آزمایی با کتاب‌ها](BOOK_AUDIT.md) · '
             '[فهرست روزبه‌روز](data/SCHEDULE.md) · '
             '[بستهٔ کامل](finals-public-1405-1406.zip)', '',
             '| آزمون | Word | PDF |', '|---|---|---|']
    for meta in rows:
        rel = Path(meta['directory']).relative_to('دوازدهم/finals-public')
        lines.append(f"| {meta['title']} | [Word](<{rel}/{meta['stem']}.docx>) | "
                     f"[PDF](<{rel}/{meta['stem']}.pdf>) |")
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
