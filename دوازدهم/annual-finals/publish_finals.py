"""Publish the experimental finals-layer files into `دوازدهم/annual-finals/` only.

The approved plans in `دوازدهم/` and `برنامه تحصیلی/` are never touched.
"""
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent        # دوازدهم/annual-finals
DATA = BASE / 'data'
DOCX = ROOT / '.work/d12finals/docx'
PDF = ROOT / '.work/d12finals/render'


def main():
    (ROOT / 'دوازدهم/README.md')  # safeguard: the approved README is never regenerated here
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
    readme(rows)
    bundle(ids)
    print('published', len(rows), 'finals-layer plans')


def audit(rows):
    """Record the final, rendered state of every finals box in one JSON file."""
    import re
    out = []
    for meta in rows:
        for day in meta['days']:
            for box in day['boxes']:
                if box.get('subject') != 'دروس نهایی':
                    continue
                out.append(dict(plan=meta['id'], date=day['date'], iso=day['iso'],
                                weekday=day['name'], stage=box.get('stage'),
                                topic=box['topic'], hours=box['hours'],
                                day_hours=day['hours'], day_tests=day['tests'],
                                boxes_that_day=len(day['boxes'])))
    (BASE / 'AUDIT.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print('audit rows', len(out))


def readme(rows):
    base_rel = 'دوازدهم/annual-finals'
    lines = ['# لایهٔ آزمایشی دروس نهایی (زودبیست)', '',
             '**این پوشه یک نسخهٔ مجزا و آزمایشی است و با برنامهٔ اصلی قاطی نمی‌شود.** '
             'فایل‌های تأییدشده در [دوازدهم](../README.md) و [برنامه تحصیلی](../../برنامه%20تحصیلی/README.md) '
             'دست‌نخورده‌اند.', '',
             'روی همان قالب و همان هندسهٔ برنامهٔ اصلی، به هر روز مطالعه یک باکس ۱ ساعتهٔ **دروس نهایی** '
             'اضافه شده است: ۱۲ صفحه در هر باکس، با نام درس، مبحث و شمارهٔ صفحه، به ترتیب نزدیک‌ترین '
             'آزمون عمومی. جمع ساعت روز و جمع ساعت هفته به‌طور خودکار یک ساعت بالا می‌رود؛ تعداد تست هیچ '
             'هفته‌ای تغییر نکرده است.', '',
             'جزئیات فرمول و فهرست روزبه‌روز: [FORMULA.md](FORMULA.md) · [SCHEDULE.md](data/SCHEDULE.md) · '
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
            z.write(ROOT / meta['directory'] / (meta['stem'] + '.docx'), str(rel / (meta['stem'] + '.docx')))
            z.write(ROOT / meta['directory'] / (meta['stem'] + '.pdf'), str(rel / (meta['stem'] + '.pdf')))
    print('bundle', out.name, out.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
