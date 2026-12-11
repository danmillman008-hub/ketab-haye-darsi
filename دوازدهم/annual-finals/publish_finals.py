"""Publish the finals-layer files into `دوازدهم/annual-finals/` only.

The approved plans in `دوازدهم/` and `برنامه تحصیلی/` are never touched.
"""
import json
import shutil
import zipfile
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent          # دوازدهم/annual-finals
DATA = BASE / 'data'
DOCX = ROOT / '.work/d12finals/docx'
PDF = ROOT / '.work/d12finals/render'


def main():
    ids = sorted(p.stem for p in DATA.glob('*.json'))
    rows = []
    for pid in ids:
        meta = json.loads((DATA / f'{pid}.json').read_text())
        fid = meta['id']
        docx, pdf = DOCX / (fid + '.docx'), PDF / (fid + '.pdf')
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
    print('published', len(rows), 'finals-layer plans')


def audit(rows):
    """The final, rendered state of every finals box, in one JSON file."""
    out = []
    for meta in rows:
        for day in meta['days']:
            for box in day['boxes']:
                if box.get('subject') != 'دروس نهایی' or not box.get('pages'):
                    continue
                out.append(dict(plan=meta['id'], date=day['date'], iso=day['iso'],
                                weekday=day['name'], topic=box['topic'],
                                pages=box['pages'], hours=box['hours'],
                                day_hours=day['hours'], day_tests=day['tests'],
                                boxes_that_day=len(day['boxes'])))
    (BASE / 'AUDIT.json').write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                     encoding='utf-8')
    print('audit rows', len(out))


def schedule_md(rows):
    """One line per finals box, grouped by month, for a quick read."""
    seen, lines = set(), ['# فهرست روزبه‌روز دروس نهایی', '',
                          '| تاریخ | درس | مبحث و صفحه | ساعت |', '|---|---|---|---|']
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
                hours = str(box['hours']).translate(
                    str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹'))
                lines.append(f"| {day['date']} | {head} | {tail} | {hours} |")
    (DATA / 'SCHEDULE.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def readme(rows):
    base_rel = 'دوازدهم/annual-finals'
    lines = ['# لایهٔ دروس نهایی (دروس عمومی)', '',
             '**این پوشه نسخهٔ مجزاست و برنامهٔ اصلی را تغییر نمی‌دهد.** فایل‌های تأییدشده در '
             '[دوازدهم](../README.md) و [برنامه تحصیلی](../../برنامه%20تحصیلی/README.md) '
             'دست‌نخورده‌اند.', '',
             'روی همان تقویم و همان قالب برنامهٔ اصلی — از ۴ مهر تا ۲۰ خرداد — به هر روز مطالعه '
             'یک باکس **دروس نهایی** اضافه شده است: **۱ ساعت در روزهای معمولی و ۲ ساعت در '
             'روزهای ۷ ساعته**؛ ۱۲۶ باکس، ۱۸۸ ساعت. هر باکس فقط نام درس، مبحث، صفحه و ساعت را '
             'می‌گوید؛ ساعت روز از ۱۰ و تعداد باکس‌ها از ۶ بیشتر نمی‌شود و تعداد تست‌ها تغییر '
             'نکرده است.', '',
             'جزئیات: [FORMULA.md](FORMULA.md) · [فهرست روزبه‌روز](data/SCHEDULE.md) · '
             '[بستهٔ کامل](annual-finals-1405-1406.zip)', '',
             '| آزمون | Word | PDF |', '|---|---|---|']
    for meta in rows:
        rel = Path(meta['directory']).relative_to(base_rel)
        lines.append(f"| {meta['title']} | [Word](<{rel}/{meta['stem']}.docx>) | "
                     f"[PDF](<{rel}/{meta['stem']}.pdf>) |")
    lines.append('')
    (BASE / 'README.md').write_text('\n'.join(lines), encoding='utf-8')


def bundle(ids):
    out = BASE / 'annual-finals-1405-1406.zip'
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(BASE / 'README.md', 'README.md')
        z.write(BASE / 'FORMULA.md', 'FORMULA.md')
        z.write(DATA / 'SCHEDULE.md', 'SCHEDULE.md')
        for pid in ids:
            meta = json.loads((DATA / f'{pid}.json').read_text())
            rel = Path(meta['directory']).relative_to('دوازدهم/annual-finals')
            z.write(ROOT / meta['directory'] / (meta['stem'] + '.docx'),
                    str(rel / (meta['stem'] + '.docx')))
            z.write(ROOT / meta['directory'] / (meta['stem'] + '.pdf'),
                    str(rel / (meta['stem'] + '.pdf')))
    print('bundle', out.name, out.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
