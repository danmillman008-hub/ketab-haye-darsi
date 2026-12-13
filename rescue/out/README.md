# خروجی برنامه

| فایل | چیست |
|---|---|
| `barnameh-ye-kamel.pdf` | **نسخهٔ چاپی** — ۲ صفحهٔ مقدمه + ۲۸ برگ، هر برگ یک صفحه |
| `barnameh-ye-kamel.html` | همان محتوا برای مرور در مرورگر (فونت کنارش هست) |
| `program.json` | دادهٔ کامل برای بازبینی ماشینی |

بازتولید همه‌چیز:

    python3 rescue/scripts/verify_program.py   # اول کنترل‌ها
    python3 rescue/scripts/render_program.py   # بعد رندر

نیازمندی‌ها: `jdatetime`, `reportlab`, `arabic-reshaper`, `python-bidi`, `pymupdf`.
فونت: `rescue/assets/fonts/Vazirmatn-*.ttf` (SIL OFL 1.1).
