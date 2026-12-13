// PDF از همان Word — با همان مبدلی که ریپوی اصلی استفاده می‌کند.
// اجرا از ریشهٔ rescue/:  node scripts/render_pdf.mjs
import {createConverter} from '@deepseek-ai/libreoffice-kit';
import path from 'node:path';
import fs from 'node:fs/promises';

const R = path.resolve(import.meta.dirname, '..');
const inputPath = path.join(R, 'out/barnameh-ye-najat.docx');
const outputPath = path.join(R, 'out/barnameh-ye-najat.pdf');
await fs.rm(outputPath, {force: true});   // مبدل روی فایل موجود خطا می‌دهد
const c = await createConverter({timeoutMs: 240000,
                                 fontDirectories: [path.join(R, 'assets/word-fonts')]});
try {
  const r = await c.render({inputPath, outputPath});
  console.log(JSON.stringify(r));
  if (r.pageCount !== 28) throw new Error(`تعداد صفحه ${r.pageCount} ≠ ۲۸`);
} finally { await c.dispose(); }
