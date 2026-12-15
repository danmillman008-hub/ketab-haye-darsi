// PDF از همان Word — با همان مبدلی که ریپوی اصلی استفاده می‌کند.
// اجرا از ریشهٔ rescue/:  node scripts/render_pdf.mjs [مسیرِ manifest]
//
// یک فایل PDF برای هر آزمون، کنار همان .docx. تعداد صفحهٔ هر PDF باید
// دقیقاً با شمار برگِ ثبت‌شده در manifest برابر باشد (آزمونِ ۲ هفته‌ای = ۴ برگ).
// پیش‌فرض: out/manifest.json (برنامهٔ اصلی)؛
// لایهٔ نهایی: node scripts/render_pdf.mjs out/manifest-finals.json
import {createConverter} from '@deepseek-ai/libreoffice-kit';
import path from 'node:path';
import fs from 'node:fs/promises';

const R = path.resolve(import.meta.dirname, '..');
const manArg = process.argv[2] || 'out/manifest.json';
const manifest = JSON.parse(
    await fs.readFile(path.join(R, manArg), 'utf8'));

const c = await createConverter({
  timeoutMs: 300000,
  fontDirectories: [path.join(R, 'assets/word-fonts')],
});

let bad = [];
let done = 0;
try {
  for (const entry of manifest) {
    const inputPath = path.join(R, entry.path);
    const outputPath = inputPath.replace(/\.docx$/, '.pdf');
    await fs.rm(outputPath, {force: true});   // مبدل روی فایل موجود خطا می‌دهد
    const r = await c.render({inputPath, outputPath});
    done++;
    if (r.pageCount !== entry.pages) {
      bad.push(`${entry.label}: PDF ${r.pageCount} برگ ≠ ${entry.pages} برگ`);
    }
    console.log(`  ${String(r.pageCount).padStart(2)} برگ  ${entry.label}`);
  }
} finally {
  await c.dispose();
}

console.log(`\n${done}/${manifest.length} فایل PDF ساخته شد.`);
if (bad.length) {
  console.error('شمار صفحه درست نیست:\n  ' + bad.join('\n  '));
  process.exit(1);
}
console.log('شمار صفحهٔ همه با برنامه می‌خواند.');
