# خروجی برنامه

| فایل | چیست |
|---|---|
| `barnameh-ye-najat.docx` | **فایل اصلی** — Word قابل ویرایش، روی قالب تأییدشدهٔ رتبه‌لند |
| `barnameh-ye-najat.pdf` | PDF — از همان Word رندر شده، نه از یک چیز دیگر |
| `program.json` | دادهٔ کامل برای بازبینی ماشینی |

۲۸ برگ · ۲ برگ برای هر هفته (برگ اول شنبه‌تا‌دوشنبه، برگ دوم سه‌شنبه‌تا‌جمعه).

بازتولید از ریشهٔ `rescue/`:

    ../_scratch/venv/bin/python scripts/verify_program.py
    ../_scratch/venv/bin/python scripts/build_word.py
    node scripts/render_pdf.mjs

نیازمندی‌ها: `python-docx`, `lxml`, `jdatetime` · `@deepseek-ai/libreoffice-kit` (npm).
فونت: `assets/word-fonts/Vazirmatn-*.ttf` — درون Word جاسازی می‌شود.
