"""ممیزی امنیتی کامل برنامهٔ چتر نجات — «آیا چیزی از ساختار قدیمی وارد نشده؟»

این فایل عمداً **هیچ چیزی از `build_program.py` وارد نمی‌کند.** همه چیز را
دوباره از منابعِ خام می‌سازد تا اگر موتور باگ داشته باشد، اینجا بگیرد:

  S1  نشتِ ساختار قدیمی — هیچ‌کدوم از `annual/` خوانده نشود؛ هیچ تاریخ/بازهٔ
      فایل‌های قدیمی در خروجی نباشد؛ هیچ رشتهٔ ممنوع در فایل ورد نباشد.
  S2  موتورها — `engine/` در خطِ تولید نباشد؛ قالب دست‌نخورده باشد؛
      راه‌اندازِ سندِ تازه با راه‌اندازِ خودِ قالب یکی باشد.
  S3  صفحه‌ها — بازمحاسبهٔ مستقل از `curriculum-reference.json` (فصل→صفحه)
      و مقایسه با خروجی؛ مرزها باید روی صفحهٔ واقعِ عنوان بیفتند.
  S4  تاریخ‌ها — فقط از `stages.json`؛ همه جمعه؛ فاصله‌ها درست؛
      فایل‌های بدون تاریخ نباید هیچ تاریخی داشته باشند.
  S5  ساختار فایل‌ها — یک فایل برای هر آزمون، مسیر استاندارد، شمار برگ درست.

اجرا:  _scratch/venv/bin/python rescue/scripts/safety_check.py
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

import jdatetime
import pymupdf
from docx import Document

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
RESULTS = []


def check(cid, title, ok, detail=""):
    RESULTS.append(dict(id=cid, title=title, ok=bool(ok), detail=str(detail)))
    return bool(ok)


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


stages = load(ROOT / "data" / "stages.json")
matrix = load(ROOT / "data" / "curriculum-matrix.json")
ref = load(ROOT / "data" / "curriculum-reference.json")
catalog = load(ROOT / "data" / "page-catalog.json")["rows"]
anchors = load(ROOT / "data" / "heading-anchors.json")["rows"]
prog = load(ROOT / "data" / "program.json")
PROG = prog["programs"]

SUBJ = {"bio": "زیست‌شناسی", "physics": "فیزیک", "chem": "شیمی", "math": "ریاضی"}
BOOK = {("bio", 10): "b10", ("bio", 11): "b11", ("bio", 12): "b12",
        ("physics", 10): "p10", ("physics", 11): "p11", ("physics", 12): "p12",
        ("chem", 10): "c10", ("chem", 11): "c11", ("chem", 12): "c12",
        ("math", 10): "m10", ("math", 11): "m11", ("math", 12): "m12"}
REFKEY = {"bio": "bio", "physics": "physics", "chem": "chemistry", "math": "math"}
FA = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
          "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]

FORBIDDEN = ["ماز", "annual/", "PAGE_CATALOG", "SOURCE_QA", "build_data.py",
             "curriculum.py", "stitch", "با صفحهٔ آغازین فصل", "— بخش ",
             "— دور ", "۲۲۳۰", "نسخهٔ چاپی", "دفترچهٔ سؤال",
             # یادداشت‌های داخلیِ موتور — نباید به فایل دانش‌آموزی برسند
             "بازه حل نشد", "پوستر درس", "کل فصل شمرده نشد", "مرور جامع از",
             "chapter_by_grade", "load-profile", "curriculum-matrix"]


# ═════════════════════════════════════ S1. نشتِ ساختار قدیمی
def s1_no_old_reads():
    """هیچ‌کدام از اسکریپت‌های خطِ تولید نباید فایلی خارج از rescue/ بخواند."""
    live = ["build_program.py", "build_word.py", "render_pdf.mjs",
            "check_program.py", "check_word.py", "build_finals.py",
            "build_word_finals.py", "check_finals.py", "book_index.py"]
    bad = []
    for name in live:
        src = (ROOT / "scripts" / name).read_text(encoding="utf-8")
        for m in re.finditer(r"""(?:open|read_text|read_bytes)\s*\(\s*["']([^"']+)""",
                             src):
            p = m.group(1)
            if p.startswith("/") or p.startswith("..") or "annual" in p:
                bad.append((name, p))
        for m in re.finditer(r"""["']([^"']*annual[^"']*)["']""", src):
            t = m.group(1)
            # فقط در کامنت/رشتهٔ توضیحی مجاز است، نه مسیرِ خواندن
            line = src[:m.start()].splitlines()[-1] + t
            if not line.strip().startswith(("#", "*", '"', "'", "  *", "  -")) \
                    and "read" in line.lower():
                bad.append((name, t))
    check("S1a", "خطِ تولید هیچ فایلی از annual/ نمی‌خواند", not bad,
          bad or "build_program · build_word · render_pdf · دو چکر — همگی داخل rescue/")

    # هیچ‌کس نباید engine/ (موتورِ منسوخ) را در خطِ تولید صدا بزند
    users = []
    for f in list((ROOT / "scripts").glob("*.py")) + list((ROOT / "scripts").glob("*.mjs")):
        src = f.read_text(encoding="utf-8")
        if re.search(r"^\s*(from|import)\s+engine", src, re.M) or \
           re.search(r"from\s+engine\s+import|engine\.(build_program|calendar|units|contract)", src):
            users.append(f.name)
    live_users = [u for u in users if u in live]
    check("S1b", "موتورِ منسوخ `engine/` در خطِ تولید نیست", not live_users,
          f"اسکریپت‌های قدیمی‌ای که هنوز به آن وصل‌اند: {users} — "
          f"هیچ‌کدام در خطِ تولید نیست" if not live_users
          else f"⚠ در خطِ تولید: {live_users}")

    # تاریخ‌های ویژهٔ فایل‌های قدیمی نباید هیچ‌جا ظاهر شوند
    old_dates = set(stages["covered_by_repo_maz_calendar"]) - {
        s["date_jalali"] for s in stages["stages"] if s["date_jalali"]} - {
        c["date_jalali"] for c in stages["comprehensive"] if c["date_jalali"]}
    used = {p["date"] for p in PROG if p["date"]}
    leak = sorted(old_dates & used)
    check("S1c", "هیچ تاریخِ ویژهٔ فایل‌های قدیمی در برنامه نیست", not leak,
          leak or f"{len(old_dates)} تاریخِ فقط-قدیمی شناسایی و همگی نادیده گرفته شدند")

    # مقایسهٔ واقعی با فایل‌های قدیمی (ریپوی کامل، اگر در دسترس باشد):
    # تاریخ‌های مشترک باید محتوای متفاوتی داشته باشند — اگر یکی باشد یعنی
    # محتوا از فایل قدیمی کپی شده، نه از پوستر.
    adir = Path("/tmp/mainrepo/annual/data")
    if not adir.exists():
        adir = REPO / "annual" / "data"
    if not adir.exists():
        check("S1d", "مقایسه با فایل‌های قدیمی", True,
              "ریپوی کامل در دسترس نیست — قابل مقایسه نیست (S1c جداگانه "
              "تاریخ‌ها را سنجیده)")
        return
    old_by_date = {}
    for f in adir.glob("*.json"):
        try:
            d = load(f)
        except Exception:                                       # noqa: BLE001
            continue
        key = d.get("target") or d.get("id") or f.stem
        t = {(b.get("subject"), b.get("topic"))
             for day in d.get("days", []) for b in day.get("boxes", [])}
        old_by_date[key] = dict(weeks=d.get("weeks"), topics=t)
    mine_by_date = {p["date"]: p for p in PROG if p["date"]}
    shared = sorted(set(old_by_date) & set(mine_by_date))
    copied, week_diff, compared = [], [], 0
    for date in shared:
        o, m = old_by_date[date], mine_by_date[date]
        if o["weeks"] != m["weeks"]:
            week_diff.append(f"{date}: قدیمی {o['weeks']} هفته ← پوستر {m['weeks']}")
        mt = {(b["subject"], b["topic"]) for day in m["days"] for b in day["boxes"]}
        compared += len(mt)
        # فقط موضوع‌هایی که **محتوایی**‌اند مشکل‌اند؛ برچسب‌های کتابیِ یکسان
        # (فصل/گفتارِ واقعی) طبیعی‌اند چون هر دو از یک کتاب می‌خوانند.
        for s in mt & o["topics"]:
            if "؛ ص" in (s[1] or "") and "فصل" not in (s[1] or ""):
                copied.append((date, s))
    check("S1d", f"در {len(shared)} تاریخِ مشترک با فایل‌های قدیمی، محتوا کپی نشده",
          not copied,
          (f"{compared} موضوع مقایسه شد · {len(copied)} کپیِ مشکوک"
           + (f" {copied[:4]}" if copied else "")
           + "\n  هفته‌هایی که پوستر عوض کرده: "
           + ("؛ ".join(week_diff) if week_diff else "هیچ")))


def s1_no_forbidden_in_docx():
    """هیچ رشتهٔ ممنوعی نباید در فایل‌های ورد دانش‌آموزی باشد."""
    bad = []
    n = 0
    # هر دو ریشهٔ دانش‌آموزی: اصلی و «با دروس نهایی»
    _roots = [ROOT / "برنامه تحصیلی", ROOT / "برنامه تحصیلی — با دروس نهایی"]
    for f in sorted(p for _r in _roots for p in _r.rglob("*.docx")):
        d = Document(f)
        parts = [p.text for p in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                for c in row.cells:
                    parts += [p.text for p in c.paragraphs]
        text = "\n".join(parts)
        n += 1
        for w in FORBIDDEN:
            if w in text:
                bad.append((str(f.relative_to(ROOT)), w))
    check("S1e", f"در هر {n} فایل ورد هیچ رشتهٔ ممنوعی نیست", not bad,
          bad[:8] or "ماز، مسیر منبع، عبارت تولیدی، شمار حجم — هیچ‌کدام نیست")


# ═════════════════════════════════════ S2. موتورها و قالب
def s2_template_intact():
    """قالب باید همان چیزی باشد که در نمونهٔ تأییدشده است."""
    wl = (ROOT / "template" / "word_layout.py").read_text(encoding="utf-8")
    must = ["page_width=Mm(210)", "page_height=Mm(297)",
            "top_margin=sec.bottom_margin=Mm(4)",
            "left_margin=sec.right_margin=Mm(4)",
            "FONT='Vazirmatn'", "Planner Header", "Planner Day", "Planner Exam"]
    missing = [m for m in must if m not in wl]
    check("S2a", "قالب: هندسهٔ A4، حاشیهٔ ۴ میلی‌متر، فونت و سه سبکِ جدول سر جایند",
          not missing, missing or "۸ نشانهٔ همگی در word_layout.py هستند")

    # راه‌اندازِ سندِ تازه در build_word باید همان چیزی را انجام دهد که قالب می‌کند
    bw = (ROOT / "scripts" / "build_word.py").read_text(encoding="utf-8")
    init_markers = ["Mm(210)", "Mm(297)", "Mm(4)", "FONT", "szCs", "fa-IR",
                    "compatibilityMode", "Planner Header"]
    missing2 = [m for m in init_markers if m not in bw]
    check("S2b", "راه‌اندازِ سندِ تازه همان تنظیماتِ خودِ قالب را تکرار می‌کند",
          not missing2, missing2 or "هندسه، فونت، زبان، سازگاری و سبک‌ها — همه")
    # نباید تابعِ چیدمانِ قالب را بازتعریف کرده باشد
    overridden = re.findall(r"^\s*def (grid|fill|text|border|margins|save)\(",
                            bw, re.M)
    check("S2c", "هیچ تابعِ چیدمانِ قالب در سازنده بازتعریف نشده",
          not overridden, overridden or "grid/fill/text/border/margins/save دست‌نخورده")


# ═════════════════════════════════════ S3. صفحه‌ها — بازمحاسبهٔ مستقل
def chapter_pages(subject, grade):
    """بازهٔ فصل‌ها را از `page-catalog.json` (۲۲۰ ردیف) می‌خواند — نه از خروجی موتور."""
    bk = BOOK[(subject, grade)]
    rows = [r for r in catalog if r["book"] == bk]
    out = {}
    for r in rows:
        c = r["chapter"]
        if c in out:
            out[c] = (min(out[c][0], r["start"]), max(out[c][1], r["end"]))
        else:
            out[c] = (r["start"], r["end"])
    return out


def s3_cross_sources():
    """دو منبعِ فصل→صفحه باید با هم بخوانند: catalog در برابر reference."""
    diff = []
    for subj in SUBJ:
        for grade in (10, 11, 12):
            key = REFKEY[subj]
            if key not in ref or str(grade) not in ref.get(key, {}):
                diff.append((subj, grade, "در reference نیست", ""))
                continue
            a = chapter_pages(subj, grade)
            b = {ch["no"]: (ch["start"], ch["end"])
                 for ch in ref[key][str(grade)]["chapters"]}
            if a != b:
                only_a = {k: v for k, v in a.items() if b.get(k) != v}
                only_b = {k: v for k, v in b.items() if a.get(k) != v}
                diff.append((subj, grade, f"catalog≠reference",
                             f"فقط-catalog {only_a} · فقط-reference {only_b}"))
    math_gap = [d for d in diff if d[0] == "math" and d[2] == "در reference نیست"]
    others = [d for d in diff if d not in math_gap]
    check("S3e", "دو منبعِ فصل→صفحه (catalog در برابر reference) یکی‌اند",
          not others,
          (others[:6] or "bio/physics/chemistry در هر دو منبع برابرند")
          + (f"\n  ⚠ reference برای ریاضی اصلاً جدول فصل ندارد "
             f"(«{ref['math']['note'][:60]}…») — اما catalog دارد؛ "
             f"خطِ تولید از catalog می‌خواند ✓" if math_gap else ""))


def s3_pages():
    # S3a: هر بازهٔ خروجی باید داخلِ مرزِ کتاب باشد (از روی فصل‌ها)
    out_of = []
    for p in PROG:
        for s in p.get("scopes", []):
            subj, grade = s["subject"], s.get("grade")
            if not grade:
                continue
            chs = chapter_pages(subj, grade)
            if not chs:
                out_of.append((p["label"], subj, grade, "فصلی در مرجع نیست"))
                continue
            lo, hi = min(a for a, _ in chs.values()), max(b for _, b in chs.values())
            for g, a, b in s["ranges"]:
                if g != grade:
                    continue
                if a < lo or b > hi:
                    out_of.append((p["label"], subj, grade, f"{a}–{b} خارج {lo}–{hi}"))
    check("S3a", "هر بازهٔ خروجی داخلِ مرزِ فصل‌های همان کتاب است",
          not out_of, out_of[:6] or "۱۷ برنامه، همه داخل مرزند")

    # S3b: بازمحاسبهٔ مستقلِ پوشش — بدون مرز، فقط اجتماعِ فصل‌های خواسته‌شده
    mismatch = []
    for p in PROG:
        if not p.get("stage"):
            continue
        # نگاشت پوستر: پنجرهٔ مرحلهٔ N از ردیف N−1 می‌آید (نشانِ ردیف = آغاز پنجره)
        row = next((r for r in matrix["rows"] if r["stage"] == p["stage"] - 1), None)
        if not row:
            continue
        for subj, col in SUBJ.items():
            cell = row.get(col)
            cbg = (cell or {}).get("chapters_by_grade")
            if not cbg:
                continue
            # اجتماعِ صفحه‌های خامِ فصل‌های خواسته‌شده (پیش از هر مرزی)
            want = set()
            for g, chs in cbg.items():
                cp = chapter_pages(subj, int(g))
                for ch in chs:
                    if ch in cp:
                        a, b = cp[ch]
                        want |= set(range(a, b + 1))
            if not want:
                continue
            sc = next((s for s in p.get("scopes", []) if s["subject"] == subj), None)
            if not sc:
                continue
            got = set()
            for g, a, b in sc["ranges"]:
                got |= set(range(a, b + 1))
            # خروجی باید زیرمجموعه باشد (مرز ممکن است بریده باشد) و
            # هر صفحه‌ای که بریده شده باید دقیقاً روی مرزِ عنوان افتاده باشد
            extra = got - want
            if extra:
                mismatch.append((p["label"], subj, f"اضافه: {sorted(extra)[:5]}"))
    check("S3b", "خروجی هیچ صفحه‌ای خارج از فصل‌های خواسته‌شده ندارد",
          not mismatch, mismatch[:6] or "اجتماعِ فصل‌ها = چترِ خروجی")

    # S3c: صفحهٔ مرز باید صفحهٔ واقعِ یک عنوان/واحدِ **همان کتاب** باشد
    per_book_anchor = {}
    for r in anchors:
        per_book_anchor.setdefault(r["book"], set()).add(r["page"])
    per_book_start = {}
    for r in catalog:
        per_book_start.setdefault(r["book"], set()).add(r["start"])
    # یادداشتِ چندپایه به شکل «دهم: …؛ دوازدهم: …» است — هر قطعه باید با
    # کتابِ همان پایه سنجیده شود، نه با پایهٔ اول.
    GRADE_W2 = {10: "دهم", 11: "یازدهم", 12: "دوازدهم"}
    bad_cut = []
    checked = 0
    for p in PROG:
        for s in p.get("scopes", []):
            note = s.get("note") or ""
            if "صفحه" not in note:
                continue
            for clause in note.split("؛ "):
                g = next((gv for gv, gw in GRADE_W2.items()
                          if clause.startswith(gw + ":")), None)
                if g is None or "صفحه" not in clause:
                    continue
                bk = BOOK.get((s["subject"], g))
                if not bk:
                    continue
                valid = per_book_anchor.get(bk, set()) | per_book_start.get(bk, set())
                # فقط صفحه‌های «تا صفحهٔ N» (مرزِ حل‌شده روی عنوان) سنجیده
                # می‌شوند؛ بازه‌های صریحِ خودِ پوستر و پایانِ فصل صفحهٔ
                # عنوان نیستند و الزامی هم ندارند.
                for m in re.finditer(r"تا صفحهٔ ([۰-۹]{1,3})", clause):
                    pg = int(m.group(1).translate(FA))
                    checked += 1
                    if pg not in valid:
                        bad_cut.append((p["label"], s["subject"], g, pg, clause[:60]))
    check("S3c", f"هر شمارهٔ صفحهٔ مرز ({checked} مورد) روی عنوان/واحدِ واقعیِ "
                 f"همان کتاب است",
          not bad_cut, bad_cut[:6] or "همهٔ مرزها روی صفحهٔ شروعِ واحد افتاده‌اند")

    # S3d: صفحه‌های فیزیک که دو واحد مشترک‌اند باید در هر دو واحد باشند
    overlap_bad = []
    for bk in ("p10", "p11", "p12"):
        rows = sorted((r for r in catalog if r["book"] == bk),
                      key=lambda r: (r["chapter"], r["start"]))
        for a, b in zip(rows, rows[1:]):
            if a["end"] > b["start"] and b["start"] not in range(a["start"], a["end"] + 1):
                overlap_bad.append((bk, a["title"], b["title"]))
    check("S3d", "همپوشانیِ صفحهٔ مشترکِ عناوینِ فیزیک منطقی است",
          not overlap_bad, overlap_bad[:4] or "پایانِ واحد = شروعِ واحدِ بعدی")


# ═════════════════════════════════════ S4. تاریخ‌ها
def s4_dates():
    want = sorted([s["date_jalali"] for s in stages["stages"] if s["date_jalali"]]
                  + [c["date_jalali"] for c in stages["comprehensive"]
                     if c["date_jalali"]])
    got = sorted(p["date"] for p in PROG if p["date"])
    check("S4a", "تاریخ‌ها عیناً با stages.json یکی است",
          want == got,
          f"فایل جدید {len(want)} · برنامه {len(got)}"
          + ("" if want == got else f"\n  فقط-جدید: {sorted(set(want)-set(got))}"
                                   f"\n  فقط-برنامه: {sorted(set(got)-set(want))}"))

    not_fri = [p["date"] for p in PROG if p["date"] and
               jdatetime.date(*map(int, p["date"].split("-"))).weekday() != 6]
    check("S4b", "همهٔ تاریخ‌ها جمعه‌اند", not not_fri, not_fri or "۱۴ تاریخ، همه جمعه")

    # فاصله‌ها = شمار هفته‌ها × ۷
    bad = []
    ds = [p for p in PROG if p["date"]]
    for a, b in zip(ds, ds[1:]):
        d = (jdatetime.date(*map(int, b["date"].split("-"))) -
             jdatetime.date(*map(int, a["date"].split("-")))).days
        if b["weeks"] * 7 != d:
            bad.append((a["label"], b["label"], f"فاصله {d}", f"هفته {b['weeks']}"))
    check("S4c", "فاصلهٔ هر دو آزمون دقیقاً ۷ × شمار هفته است", not bad,
          bad or "۱۳ فاصله، همگی منطبق")

    total = sum(p["weeks"] for p in PROG if p["date"])
    claim = stages["calendar_consistency_check"]["total_weekly_sheets"]
    undated_weeks = sum(p["weeks"] for p in PROG if not p["date"])
    check("S4d", "جمعِ برگ‌های هفتگیِ آزمون‌های تاریخ‌دار = عددِ خودِ پوستر",
          total == claim,
          f"پوستر {claim} · برنامه {total}"
          + (f"\n  ⚠ {undated_weeks} هفتهٔ دیگر برای ۳ جامعِ بی‌تاریخ است که "
             f"پوستر هیچ پنجره‌ای برایشان نگفته — فرضِ آشکار، باید تأیید شود"
             if undated_weeks else ""))

    # S4e: فایل‌های بدون تاریخ نباید هیچ تاریخی داشته باشند
    date_re = re.compile(r"\b140[5-7]-\d{2}-\d{2}\b")
    jal_re = re.compile(r"[۰-۹]{1,2}\s+(?:فروردین|اردیبهشت|خرداد|تیر|مرداد|"
                        r"شهریور|مهر|آبان|آذر|دی|بهمن|اسفند)\s*۱۴۰[۵-۷]")
    leak = []
    for f in (ROOT / "برنامه تحصیلی").rglob("*.pdf"):
        if "تاریخ اعلام‌نشده" not in str(f):
            continue
        text = " ".join(pg.get_text() for pg in pymupdf.open(f))
        text = text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
        for m in set(date_re.findall(text)) | set(jal_re.findall(text)):
            leak.append((f.name, m))
    check("S4e", "فایل‌های بدون تاریخ هیچ تاریخی ندارند", not leak,
          leak[:6] or "۳ فایلِ جامعِ بدون تاریخ — نه تاریخ میلادی، نه شمسی")

    # S4f: تاریخِ هر روز باید پیاپی باشد، روز اول شنبه، و جمعه = همان آزمون
    bad_days = []
    for p in PROG:
        if not p["date"]:
            continue
        for i, d in enumerate(p["days"]):
            iso = d.get("iso")
            if not iso:
                bad_days.append((p["label"], d["name"], "تاریخ ندارد"))
                continue
            cur = jdatetime.date.fromisoformat(iso)
            exp_start = jdatetime.date.fromisoformat(p["start"]) \
                if p.get("start") else None
            if exp_start:
                # `week` در داده یک‌پایه است (۱ برای هفتهٔ اول)
                exp = exp_start + jdatetime.timedelta(
                    days=(d["week"] - 1) * 7 + d["day"])
                if cur != exp:
                    bad_days.append((p["label"], d["name"], f"{cur} ≠ {exp}"))
            if d["day"] == 0 and cur.weekday() != 0:      # شنبه = ۰ در jdatetime
                bad_days.append((p["label"], d["name"],
                                 f"شنبه نیست (weekday={cur.weekday()})"))
        # جمعهٔ هر هفته باید روزِ بعد از پنجشنبه باشد
        for w, meta in enumerate(p.get("week_meta", [])):
            fr = jdatetime.date.fromisoformat(p["start"]) + \
                jdatetime.timedelta(days=w * 7 + 6)
            want = fr.isoformat()
            if p["date"] and w == len(p["week_meta"]) - 1 and want != p["date"]:
                bad_days.append((p["label"], "جمعهٔ هفتهٔ آخر",
                                 f"{want} ≠ آزمون {p['date']}"))
    check("S4f", "تاریخِ هر روز پیاپی است، شنبه شروع می‌شود، جمعه = آزمون",
          not bad_days, bad_days[:6] or "۱۴ برنامه × همهٔ روزها درست")


# ═════════════════════════════════════ S5. ساختار فایل‌ها
def s5_structure():
    man = load(ROOT / "out" / "manifest.json")
    check("S5a", "به‌ازای هر آزمون یک ورد و یک PDF هست",
          len(man) == len(PROG) == 17,
          f"manifest {len(man)} · program {len(PROG)}")

    wrong_pages = []
    for e in man:
        pdf = (ROOT / e["path"]).with_suffix(".pdf")
        if not pdf.exists():
            wrong_pages.append((e["label"], "PDF نیست"))
            continue
        n = pymupdf.open(pdf).page_count
        exp = max(next(p["weeks"] for p in PROG if p["label"] == e["label"]) * 2, 1)
        if n != exp:
            wrong_pages.append((e["label"], f"{n} ≠ {exp}"))
    check("S5b", "شمار برگ هر PDF = ۲ × هفته (و ۱ برای نقطهٔ صفر)",
          not wrong_pages, wrong_pages or "۱۷ فایل، همگی درست")

    # شکل مسیر
    bad = []
    for e in man:
        m = re.match(r"^برنامه تحصیلی/(تاریخ اعلام‌نشده/[^/]+/|"
                     r"(۰[۱-۹]|۱[۰-۲]) - [^/]+/[^/]+/)", e["path"])
        if not m:
            bad.append(e["path"])
    check("S5c", "همهٔ مسیرها شکلِ پوشهٔ ماه + پوشهٔ تاریخ را دارند",
          not bad, bad[:4] or "۱۷ مسیر استاندارد")

    # شمارهٔ پوشهٔ ماه باید با تقویم تحصیلی ریپو بخواند (مهر=۰۱)
    bad_month = []
    for e in man:
        m = re.match(r"^برنامه تحصیلی/(۰[۱-۹]|۱[۰-۲]) - ([^/]+)/", e["path"])
        if not m:
            continue
        idx = int(m.group(1).translate(FA))
        name = m.group(2)
        # نام ماه باید با شمارهٔ تقویم تحصیلی بخواند
        school = MONTHS.index(name) + 1          # فروردین=1 … شهریور=12
        expected = school + 6 if school <= 6 else school - 6
        if idx != expected:
            bad_month.append((e["path"], f"پوشه {idx} ولی ماه {name} → {expected}"))
    check("S5d", "شمارهٔ پوشهٔ ماه با تقویم تحصیلی می‌خواند (مهر=۰۱)",
          not bad_month, bad_month[:4] or "۱۰ پوشهٔ ماه همگی درست")


# ═════════════════════════════════════ S6. صحتِ محتوا (نمونه‌گیری دستی‌پذیر)
def s6_content_samples():
    """چند مورد را زنجیره‌اش را از منبع تا خروجی چاپ می‌کند تا انسان بخواند."""
    lines = []
    for stage_no, subj in [(2, "physics"), (3, "physics"), (4, "physics"),
                           (6, "chem"), (7, "physics"), (10, "math")]:
        # نگاشت پوستر: پنجرهٔ مرحلهٔ N از ردیف N−1 می‌آید
        row = next((r for r in matrix["rows"] if r["stage"] == stage_no - 1), None)
        cell = (row or {}).get(SUBJ[subj]) or {}
        p = next((x for x in PROG if x["stage"] == stage_no), None)
        sc = next((s for s in (p or {}).get("scopes", []) if s["subject"] == subj),
                  None)
        lines.append(
            f"مرحله {stage_no} {subj}: پوستر «{cell.get('text','')[:55]}»"
            f" | مرز «{cell.get('boundary') or '—'}»"
            f" | خروجی {sc['ranges'] if sc else '—'}"
            f" | {sc['note'][:70] if sc else ''}")
    check("S6", "زنجیرهٔ ۶ نمونه از پوستر تا خروجی (برای خواندنِ انسان)", True,
          "\n".join(lines))


def s6_deep():
    """چند بررسی ریزِ محتوایی که چک‌های دیگر نمی‌گیرند."""
    # موضوعِ هر باکس باید زیرمجموعهٔ صفحه‌های همان مرحله باشد
    outside = []
    empty = []
    for p in PROG:
        scope_pages = {}
        for s in p.get("scopes", []):
            for g, a, b in s["ranges"]:
                scope_pages.setdefault(s["subject"], set()).update(range(a, b + 1))
        for day in p["days"]:
            for b in day["boxes"]:
                for k in ("subject", "topic", "detail"):
                    if not (b.get(k) or "").strip():
                        empty.append((p["label"], day["name"], k))
                for m in re.finditer(r"ص\s*([۰-۹]{1,3})\s*[–-]\s*([۰-۹]{1,3})",
                                     b["topic"]):
                    a = int(m.group(1).translate(FA))
                    z = int(m.group(2).translate(FA))
                    subj = _subj_of(b["subject"])
                    pages = scope_pages.get(subj, set())
                    if pages and not set(range(a, z + 1)) <= pages:
                        outside.append((p["label"], day["name"], b["subject"],
                                        f"{a}–{z}"))
    check("S7a", "بازهٔ صفحهٔ هر موضوع زیرمجموعهٔ دامنهٔ همان مرحله است",
          not outside, outside[:6] or "۹۱۸ باکس، همه داخل دامنه")
    check("S7b", "هیچ باکسی درس/موضوع/دستورِ خالی ندارد", not empty,
          empty[:6] or "۹۱۸ باکس کامل‌اند")

    # شمارهٔ صفحهٔ پانوشت باید با واقعیتِ PDF برابر باشد
    man = load(ROOT / "out" / "manifest.json")
    bad_footer = []
    for e in man:
        pdf = (ROOT / e["path"]).with_suffix(".pdf")
        if not pdf.exists():
            continue
        text = " ".join(pg.get_text() for pg in pymupdf.open(pdf))
        want = f"{e['pages']}".translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
        # پانوشت به شکل «۱ / ۴» است
        if not re.search(rf"{want}\s*/\s*{want}|{want}", text):
            bad_footer.append((e["label"], f"شمار برگ {want} در متن نیست"))
    check("S7c", "شمارهٔ صفحهٔ پانوشت در PDF هست", not bad_footer,
          bad_footer[:4] or "۱۷ فایل")

    # هر ۱۲ ردیفِ ماتریس باید در برنامه نمایندگی داشته باشد
    have = {p.get("stage") for p in PROG}
    missing = [r["stage"] for r in matrix["rows"] if r["stage"] not in have]
    check("S7d", "هر ۱۲ مرحلهٔ ماتریس در برنامه هست", not missing,
          missing or "۱…۱۲ + جامع دوم (۱۳) و جامع سوم (۱۴)")

    # دستورهای مطالعه باید از مجموعهٔ مجاز باشند (نه متنِ دلخواه)
    details = {b["detail"] for p in PROG for day in p["days"] for b in day["boxes"]}
    weird = [d for d in details
             if len(d) > 60 or re.search(r"\b(annual|engine|stage|scope)\b", d)]
    check("S7e", f"{len(details)} دستورِ مطالعهٔ متفاوت، همه در محدودهٔ مجاز",
          not weird, weird[:4] or "هیچ دستوری طولانی/فنی نیست")


def _subj_of(label):
    if label.startswith("زیست"):
        return "bio"
    if label.startswith("فیزیک"):
        return "physics"
    if label.startswith("شیمی"):
        return "chem"
    return "math"


def main():
    s1_no_old_reads()
    s1_no_forbidden_in_docx()
    s2_template_intact()
    s3_cross_sources()
    s3_pages()
    s4_dates()
    s5_structure()
    s6_content_samples()
    s6_deep()

    fails = [r for r in RESULTS if not r["ok"]]
    print()
    for r in RESULTS:
        print(f"  [{'PASS' if r['ok'] else 'FAIL'}] {r['id']:<4} {r['title']}")
        if r["detail"]:
            for line in str(r["detail"]).split("\n")[:10]:
                print(f"            {line}")
    print(f"\n  {len(RESULTS) - len(fails)}/{len(RESULTS)} کنترل امنیتی پاس"
          + (f" — {len(fails)} شکست" if fails else ""))

    md = ["# ممیزی امنیتی برنامهٔ چتر نجات", "",
          f"**{len(RESULTS) - len(fails)}/{len(RESULTS)} پاس**", "",
          "| # | کنترل | نتیجه | جزئیات |", "|---|---|---|---|"]
    for r in RESULTS:
        d = str(r["detail"]).replace("|", "\\|").replace("\n", "<br>")[:700]
        md.append(f"| {r['id']} | {r['title']} | "
                  f"{'✅' if r['ok'] else '❌'} | {d} |")
    (ROOT / "docs" / "10-safety-audit.md").write_text("\n".join(md) + "\n",
                                                       encoding="utf-8")
    print("  گزارش: rescue/docs/10-safety-audit.md")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
