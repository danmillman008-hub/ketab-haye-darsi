# -*- coding: utf-8 -*-
"""کنترل برنامهٔ چتر نجات — اینکه آیا تاریخ‌ها و سرفصل‌ها درست نوشته شده‌اند؟

چهار دسته کنترل، همه بر دادهٔ خوانده‌شده، نه بر حافظه:

  A. تاریخ‌ها     ← stages.json (پوستر = فایل جدید) + تقویم جمعه
  B. سرفصل‌ها     ← curriculum-matrix.json + page-catalog + curriculum-reference
  C. قاعده       ← فرمول ریپو (۲۷ باکس / ۴۷ ساعت / ۴۹۵ تست)
  D. دادهٔ قدیمی ← load-profile.json در برابر برنامهٔ بازسازی‌شده
  E. تناقض‌ها    ← تناقض‌های داخلِ خودِ منابع (گزارش می‌شوند، پنهان نمی‌شوند)

اجرا:  _scratch/venv/bin/python rescue/scripts/check_program.py
خروجی: جدول در ترمینال + rescue/docs/08-verification-report.md
"""
import json, re, sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
import jdatetime

FA2EN = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
RESULTS = []


def check(cid, title, ok, detail=""):
    RESULTS.append(dict(id=cid, title=title, ok=bool(ok), detail=str(detail)))
    return bool(ok)


def load(n):
    return json.loads((BASE / "data" / n).read_text(encoding="utf-8"))


stages = load("stages.json")
matrix = load("curriculum-matrix.json")
ref = load("curriculum-reference.json")
catalog = load("page-catalog.json")["rows"]
prog = load("program.json")
PROG = prog["programs"]

COL = {"bio": "زیست‌شناسی", "physics": "فیزیک", "chem": "شیمی", "math": "ریاضی"}
BOOK = {("bio", 10): "b10", ("bio", 11): "b11", ("bio", 12): "b12",
        ("physics", 10): "p10", ("physics", 11): "p11", ("physics", 12): "p12",
        ("chem", 10): "c10", ("chem", 11): "c11", ("chem", 12): "c12",
        ("math", 10): "m10", ("math", 11): "m11", ("math", 12): "m12"}
GRADE_W = {10: "دهم", 11: "یازدهم", 12: "دوازدهم"}


def book_max(subject, grade):
    bk = BOOK[(subject, grade)]
    return max(r["end"] for r in catalog if r["book"] == bk)


_SHARED = {}


def _shared(subj, grade, pages):
    """آیا همهٔ این صفحه‌ها صفحهٔ مشترکِ دو واحدِ همان کتاب‌اند؟ (قانونِ خودِ کتاب:
    عنوانِ واحدِ بعدی روی صفحهٔ پایانِ واحدِ قبلی است.)"""
    key = (subj, grade)
    if key not in _SHARED:
        bk = BOOK.get(key)
        rows = sorted((r for r in catalog if r["book"] == bk),
                      key=lambda r: (r["chapter"], r["start"]))
        s = set()
        for a, b in zip(rows, rows[1:]):
            if a["end"] >= b["start"]:
                s.update(range(b["start"], a["end"] + 1))
        _SHARED[key] = s
    return bool(pages) and all(p in _SHARED[key] for p in pages)


def fa2en(s):
    return s.translate(FA2EN)


# ══════════════════════════════════════════════ A. تاریخ‌ها
def check_dates():
    want = [s["date_jalali"] for s in stages["stages"] if s["date_jalali"]]
    want += [c["date_jalali"] for c in stages["comprehensive"] if c["date_jalali"]]
    want.sort()
    got = sorted(p["date"] for p in PROG if p["date"])
    check("A1", "تاریخ آزمون‌ها عیناً از فایل جدید (پوستر) است",
          got == want,
          f"پوستر {len(want)} تاریخ · برنامه {len(got)} تاریخ"
          + ("" if got == want else f"\n  پوستر: {want}\n  برنامه: {got}"))

    bad = [p["date"] for p in PROG if p["date"]
           and jdatetime.date(*map(int, p["date"].split("-"))).weekday() != 6]
    check("A2", "هر آزمون جمعه است", not bad, f"جمعه نیست: {bad}")

    # فاصله‌ها: چندتاییِ روزهای اعلام‌شده در پوستر باید با چندتاییِ محاسبه‌شده یکی باشد
    declared = sorted(stages["calendar_consistency_check"]["gaps_days_verified"].values())
    ds = sorted(p["date"] for p in PROG if p["date"])
    derived = sorted(
        (jdatetime.date(*map(int, b.split("-"))) -
         jdatetime.date(*map(int, a.split("-")))).days
        for a, b in zip(ds, ds[1:]))
    check("A3", "فاصلهٔ آزمون‌ها با جدول پوستر یکی است",
          declared == derived,
          f"اعلام‌شده {declared} · محاسبه‌شده {derived}"
          if declared != derived else f"{len(derived)} فاصله هم‌خوان است")

    total = sum(p["weeks"] for p in PROG if p["date"])
    claim = stages["calendar_consistency_check"]["total_weekly_sheets"]
    check("A4", "شمار برگ‌های هفتگی = عددِ خودِ پوستر",
          total == claim, f"پوستر: {claim} · برنامه: {total}")

    # هیچ تاریخی از فایل‌های قدیمی نیامده
    old = set(stages["covered_by_repo_maz_calendar"])
    only_old = sorted(old - set(want))
    used_old = sorted(set(got) & (old - set(want)))
    check("A5", "هیچ تاریخِ ویژهٔ فایل‌های قدیمی وارد برنامه نشده",
          not used_old,
          f"تاریخ‌هایی که فقط در فایل قدیمی هستند و استفاده نشد: {only_old}"
          + ("" if not used_old else f" · استفاده‌شده: {used_old}"))

    # شمار هفتهٔ هر آزمون = فاصله÷۷
    wrong = []
    prev = None
    for p in [x for x in PROG if x["date"]]:
        d = jdatetime.date(*map(int, p["date"].split("-")))
        if prev is None:
            exp_w = p["weeks"]  # مرحلهٔ ۱ پنجره ندارد
            if p["stage"] == 1 and p["weeks"] != 0:
                wrong.append((p["label"], "مرحلهٔ ۱ باید ۰ هفته باشد", p["weeks"]))
        else:
            exp_w = ((d - prev).days) // 7
            if p["weeks"] != exp_w:
                wrong.append((p["label"], f"انتظار {exp_w}", p["weeks"]))
        prev = d
    check("A6", "شمار هفتهٔ هر آزمون از فاصلهٔ تاریخ‌ها درمی‌آید", not wrong, wrong)


# ══════════════════════════════════════════════ B. سرفصل‌ها
def matrix_chapters():
    """(درس، پایه، فصل)‌هایی که پوستر خواسته — از ساختارِ خودِ ماتریس."""
    out = set()
    for r in matrix["rows"]:
        for subj, col in COL.items():
            cell = r.get(col)
            if not cell:
                continue
            cbg = cell.get("chapters_by_grade") or {}
            for g, chs in cbg.items():
                for ch in chs:
                    out.add((subj, int(g), ch, r["stage"]))
    return out


def check_topics():
    # B1: فصل‌های خواسته‌شده در کتاب وجود دارند
    missing = []
    for subj, grade, ch, stage in matrix_chapters():
        bk = BOOK[(subj, grade)]
        have = {r["chapter"] for r in catalog if r["book"] == bk}
        if ch not in have:
            missing.append((stage, subj, grade, ch, sorted(have)))
    check("B1", "هر فصلِ خواسته‌شده در فهرست فصل‌های کتاب هست", not missing,
          missing or f"{len(matrix_chapters())} مورد (درس/پایه/فصل/مرحله) بررسی شد")

    # B2: پایه‌هایی که در ساختار هست ولی در متن نام برده نشده (گزارشِ استنباط)
    grade_mismatch = []
    for r in matrix["rows"]:
        for subj, col in COL.items():
            cell = r.get(col)
            if not cell:
                continue
            named = {g for g in GRADE_W if GRADE_W[g] in (cell.get("text") or "")}
            structured = {int(g) for g in (cell.get("chapters_by_grade") or {})}
            if structured - named:
                grade_mismatch.append(
                    f"مرحله {r['stage']} {subj}: پایه {sorted(structured - named)} "
                    f"فقط از ساختار آمده — «{(cell.get('text') or '')[:60]}»")
    check("B2", "پایه‌ای که فقط از ساختار آمده، نه از متن (گزارش)", True,
          "\n".join(grade_mismatch) if grade_mismatch else
          "همهٔ پایه‌ها در متن هم نام برده شده‌اند")

    # B3: هیچ باکسی موضوعِ خالی یا متنِ ممنوع ندارد
    forbidden = ["ماز", "با صفحهٔ آغازین فصل", "— بخش", "— دور", "+14", "ص ماز"]
    bad = []
    n_boxes = 0
    for p in PROG:
        for d in p["days"]:
            for b in d["boxes"]:
                n_boxes += 1
                t = b["topic"] or ""
                if not t.strip():
                    bad.append((p["label"], d["name"], b["subject"], "خالی"))
                for f in forbidden:
                    if f in t or f in (b.get("detail") or ""):
                        bad.append((p["label"], d["name"], b["subject"], f"ممنوع: {f}"))
    check("B3", f"هر {n_boxes} باکس موضوعِ درست و بدون متنِ ممنوع دارد",
          not bad, bad[:8] or "هیچ موردی نیست")

    # B4: هر بازهٔ «ص X–Y» داخلِ مرزِ کتاب هاست
    out_of_book = []
    seen = 0
    for p in PROG:
        for d in p["days"]:
            for b in d["boxes"]:
                for m in re.finditer(r"ص\s*([۰-۹]+)(?:\s*[–-]\s*([۰-۹]+))?",
                                     b["topic"]):
                    seen += 1
                    a = int(fa2en(m.group(1)))
                    z = int(fa2en(m.group(2))) if m.group(2) else a
                    if z < a:
                        out_of_book.append((p["label"], b["subject"], a, z, "معکوس"))
                        continue
                    # مرز کتابِ همان درس (برای ریاضی از متنِ موضوع پایه خوانده می‌شود)
                    grades = [int(g) for g in GRADE_W if GRADE_W[g] in b["subject"]]
                    if not grades:
                        grades = [int(g) for g in GRADE_W if GRADE_W[g] in b["topic"]]
                    if not grades:
                        grades = [10, 11, 12]
                    lim = max(book_max(_s(b["subject"]), g) for g in grades
                              if ( _s(b["subject"]), g) in BOOK)
                    if a < 1 or z > lim:
                        out_of_book.append((p["label"], b["subject"], a, z, f">{lim}"))
    check("B4", f"هر {seen} بازهٔ صفحه داخلِ مرزِ کتاب است",
          not out_of_book, out_of_book[:8] or "همه داخل مرزند")

    # B5: صفحه‌ای حذف یا دوباره شمرده نشود — به تفکیک پایه (صفحهٔ ۱۰ در کتابِ
    # دهم همان ۱۰ صفحهٔ کتابِ دوازدهم نیست)
    overlap, gap = [], []
    for p in PROG:
        for subj, weeks in (p.get("week_ranges") or {}).items():
            seen = {}
            for wk in weeks:
                for g, a, z in wk:
                    if g is None:
                        continue
                    ps = seen.setdefault(g, set())
                    hit = ps & set(range(a, z + 1))
                    if hit:
                        overlap.append((p["label"], subj, g, sorted(hit)[:5]))
                    ps.update(range(a, z + 1))
            sc = next((s for s in p["scopes"] if s["subject"] == subj), None)
            if sc:
                want = {}
                for g, a, z in sc["ranges"]:
                    want.setdefault(g, set()).update(range(a, z + 1))
                for g in set(want) | set(seen):
                    w, s_ = want.get(g, set()), seen.get(g, set())
                    if w != s_:
                        gap.append((p["label"], subj, g,
                                    f"کم: {sorted(w - s_)[:6]}",
                                    f"اضافه: {sorted(s_ - w)[:6]}"))
    # همپوشانی فقط در صفحهٔ مشترکِ عناوین (فیزیک دارد؛ قانونِ خودِ کتاب است)
    real = [o for o in overlap if not _shared(o[1], o[2], o[3])]
    check("B5", "بازهٔ هفته‌ها نه همپوشانی دارد نه صفحه‌ای جا انداخته",
          not real and not gap,
          (real[:6] + gap[:6])
          or (f"پوشش دقیقاً برابر دامنهٔ مرحله است؛ "
              f"{len(overlap)} همپوشانی فقط در صفحهٔ مشترکِ عناوین بود")
          if not real and not gap else (real[:6] + gap[:6]))

    # B6: فصل‌هایی که در کل برنامه هرگز نیامده‌اند
    scheduled = set()
    for p in PROG:
        for s in p["scopes"]:
            for g, a, z in s["ranges"]:
                bk = BOOK.get((s["subject"], g))
                if not bk:
                    continue
                for r in catalog:
                    if r["book"] == bk and r["start"] <= z and r["end"] >= a:
                        scheduled.add((s["subject"], g, r["chapter"]))
    never = []
    for subj, grade, ch, stage in sorted(matrix_chapters()):
        if (subj, grade, ch) not in scheduled:
            never.append((stage, subj, GRADE_W[grade], ch))
    # فصل‌هایی که ماتریس اصلاً نگفته (پوشش کل کتاب)
    all_ch = set()
    for subj in COL:
        for grade in (10, 11, 12):
            for r in catalog:
                if r["book"] == BOOK[(subj, grade)]:
                    all_ch.add((subj, grade, r["chapter"]))
    never_named = sorted(all_ch - {(s, g, c) for s, g, c, _ in matrix_chapters()})
    check("B6", "فصلِ خواسته‌شده در برنامه آمده است", not never,
          never or f"{len(matrix_chapters())} مورد پوشش داده شد")
    check("B7", "فهرست فصل‌هایی که ماتریس هیچ‌جا نگفته (گزارش، نه ایراد)",
          True,
          "؛ ".join(f"{subj} {GRADE_W[g]} فصل {ch}"
                    for subj, g, ch in never_named[:14])
          + (" …" if len(never_named) > 14 else ""))

    # B8: محتوای هر آزمون باید از ردیفِ همان پنجرهٔ پوستر باشد — سلول‌های پوستر
    # برچسب «D_N تا D_{N+1}» دارند؛ بنابراین آزمونِ مرحلهٔ N (N≥2) ردیف N−1 را
    # می‌خواند و جامع دوم (stage=13) ردیف ۱۲ را. (باگِ رفع‌شده: ردیف N به پنجرهٔ N
    # می‌رفت — یک مرحله جلوتر — و ردیف ۱ هرگز برنامه‌ریزی نمی‌شد.)
    import build_program as bp
    mis, n_checked = [], 0
    for p in PROG:
        st = p.get("stage")
        mrow = (st - 1) if st else None
        if not mrow or mrow not in bp.MATRIX:
            continue
        n_checked += 1
        for subj in ("bio", "physics", "chem", "math"):
            units = bp.stage_units(mrow, subj)[0]
            want_p = bp.page_union(units) if units else 0
            sc = next((s for s in p.get("scopes", []) if s["subject"] == subj), None)
            got_p = sc["pages"] if sc else 0
            if want_p and got_p != want_p:
                mis.append((p["label"], subj, f"ردیف {mrow}",
                            f"انتظار {want_p} صفحه", f"شد {got_p}"))
    check("B8", "محتوای هر آزمون = ردیف پنجرهٔ خودش (مرحلهٔ N ← ردیف N−1)",
          not mis, mis[:8] or f"{n_checked} آزمون با ردیف پنجره‌اش برابر است")


def _s(label):
    if label.startswith("زیست"):
        return "bio"
    if label.startswith("فیزیک"):
        return "physics"
    if label.startswith("شیمی"):
        return "chem"
    return "math"


# ══════════════════════════════════════════════ C. قاعده
def check_formula():
    EH, ET = [8, 7, 9, 7, 9, 7], [70, 55, 100, 85, 100, 85]
    ORDER_E = ["زیست", "ریاضی", "زیست", "ریاضی", "زیست"]
    ORDER_O = ["فیزیک", "شیمی", "فیزیک", "شیمی"]
    bad_h, bad_t, bad_o, bad_w = [], [], [], []
    weeks = 0
    for p in PROG:
        days = p["days"]
        for i in range(0, len(days), 6):
            wk = days[i:i + 6]
            if len(wk) != 6:
                bad_w.append((p["label"], len(wk)))
                continue
            weeks += 1
            if sum(d["hours"] for d in wk) != 47 or sum(d["tests"] for d in wk) != 495:
                bad_w.append((p["label"], sum(d["hours"] for d in wk),
                              sum(d["tests"] for d in wk)))
            for d in wk:
                if d["hours"] != EH[d["day"]] or d["tests"] != ET[d["day"]]:
                    bad_h.append((p["label"], d["name"], d["hours"], d["tests"]))
                exp = ORDER_E if d["day"] % 2 == 0 else ORDER_O
                got = [b["subject"].split()[0] for b in d["boxes"]]
                if got != exp:
                    bad_o.append((p["label"], d["name"], got))
                if len(d["boxes"]) != (5 if d["day"] % 2 == 0 else 4):
                    bad_o.append((p["label"], d["name"], f"{len(d['boxes'])} باکس"))
    check("C1", "ساعت و تست هر روز دقیقاً با قاعدهٔ ریپو می‌خواند",
          not bad_h, bad_h[:6] or f"{weeks} هفته بررسی شد")
    check("C2", "هر هفته ۴۷ ساعت و ۴۹۵ تست است", not bad_w, bad_w[:6] or "همه درست‌اند")
    check("C3", "ترتیب درس‌ها و شمار باکس‌های هر روز درست است",
          not bad_o, bad_o[:6] or "زیست/ریاضی و فیزیک/شیمی جابه‌جا نشده‌اند")


# ══════════════════════════════════════════════ D. دادهٔ قدیمی
def check_against_old():
    try:
        old = load("load-profile.json")
    except FileNotFoundError:
        check("D1", "مقایسه با load-profile.json", False, "فایل نیست")
        return
    rows = {r["stage"]: r for r in old["rows"]}
    diffs = []
    for p in PROG:
        # پوستر: پنجرهٔ آزمونِ مرحلهٔ N محتوای ردیف N−1 را دارد (جامع دوم → ۱۲)
        mrow = (p["stage"] - 1) if p["stage"] else None
        if not mrow or mrow not in rows:
            continue
        r = rows[mrow]
        for subj, key in (("bio", "bio"), ("math", "math"),
                          ("physics", "phys"), ("chem", "chem")):
            want = r.get(key)
            if want is None:
                continue
            sc = next((s for s in p["scopes"] if s["subject"] == subj), None)
            if sc and sc["pages"] != want:
                diffs.append((p["stage"], subj, f"قدیمی {want}", f"تازه {sc['pages']}",
                              f"{sc['pages'] - want:+d}"))
    check("D1", "بار صفحهٔ برنامهٔ تازه در برابر load-profile قدیمی (گزارش)",
          True,
          (f"{len(diffs)} ردیف فرق دارد؛ load-profile خودِ بازسازیِ دستیِ قبلی است "
           f"و چند بازه‌اش بعدها نادرست درآمد — جزئیات:\n"
           + "\n".join(f"  مرحله {st} {subj}: {old} ← {new} ({d})"
                       for st, subj, old, new, d in diffs[:12]))
          if diffs else "برابرند")

    # D2: آیا بازه‌های فیزیکِ دادهٔ قدیمی با عبارت پوستر و فهرست عناوین کتاب می‌خوانند؟
    try:
        sys.path.insert(0, str(BASE / "scripts"))
        import build_program as bp
        from load_profile import PHYS_SUBRANGE
        wrong, right, skipped = [], 0, 0
        for (st, grade, ch), (a, b) in sorted(PHYS_SUBRANGE.items()):
            row = next((r for r in matrix["rows"] if r["stage"] == st), None)
            bd = ((row or {}).get("فیزیک") or {}).get("boundary") or ""
            if not bd:
                skipped += 1
                continue
            cut, ok, note, kind = bp.resolve_boundary(bd, "physics", int(grade), [ch])
            if not ok:
                skipped += 1
                continue
            if cut is None:            # عبارت «از … تا پایان» → پایان = پایان فصل
                rows = [r for r in catalog if r["book"] == BOOK[("physics", int(grade))]
                        and r["chapter"] == ch]
                cut = max((r["end"] for r in rows), default=None)
            if cut is None:
                skipped += 1
                continue
            new_a, new_b = (cut if isinstance(cut, tuple) else (a, cut))
            if (new_a, new_b) == (a, b):
                right += 1
            else:
                wrong.append(f"مرحله {st} · پایه {grade} · فصل {ch}: "
                             f"قدیمی «{a}–{b}» · عبارت پوستر «{new_a}–{new_b}» "
                             f"({note})")
        check("D2", "بازه‌های فیزیکِ دادهٔ قدیمی با عبارت پوستر می‌خوانند (گزارش)",
              True,
              (f"{right} درست · {len(wrong)} نادرست · {skipped} بدون عبارت مرز\n"
               + "\n".join("  " + w for w in wrong))
              if wrong else f"{right} مورد همگی درست")
    except Exception as exc:                      # noqa: BLE001
        check("D2", "بازه‌های فیزیکِ دادهٔ قدیمی", False, f"اجرا نشد: {exc}")


# ══════════════════════════════════════════════ E. تناقض‌های منابع
def check_source_conflicts():
    # E1: یادداشت هم‌پوشانی می‌گوید ۲۰ فروردین در تقویم ماز نیست، ولی در فهرست پوشش هست
    note = stages.get("overlap_note") or ""
    covered = set(stages.get("covered_by_repo_maz_calendar") or [])
    claims_absent = "۲۰ فروردین" in note
    actually_present = "1406-01-20" in covered
    conflict = claims_absent and actually_present
    check("E1", "تناقض داخلی stages.json (هم‌پوشانی در برابر فهرست پوشش)",
          not conflict,
          "«۲۰ فروردین در تقویم ماز شروع‌از‌مهر نیست» گفته شده، ولی "
          "1406-01-20 در covered_by_repo_maz_calendar هست — یکی از این دو غلط است"
          if conflict else "تناقضی نیست")

    # E2: ماتریس می‌گوید جدول فصل→صفحهٔ ریاضی در ریپو نیست؛ ولی PAGE_CATALOG دارد
    claim = matrix.get("integrity_checks_needed_before_build", [])
    says_absent = any("جدول" in c and "ریاض" in c and "ریپو" in c and "ندارد" in c
                      for c in claim)
    has_math = all(any(r["book"] == f"m{g}" for r in catalog) for g in (10, 11, 12))
    conflict2 = says_absent and has_math
    n_math = len({(r["book"], r["chapter"]) for r in catalog
                  if r["book"].startswith("m")})
    check("E2", "ادعای ماتریس دربارهٔ نبودِ جدول فصل ریاضی در ریپو",
          not conflict2,
          f"ماتریس می‌گوید جدول فصل→صفحهٔ ریاضی در ریپو نیست؛ ولی PAGE_CATALOG "
          f"{n_math} ردیف فصل برای m10/m11/m12 دارد — ادعای ماتریس قدیمی است"
          if conflict2 else "تناقضی نیست")

    # E3: ماتریس می‌گوید چند سلول شمارهٔ فصل ناموجود دارد
    check("E3", "فهرست موارد بازِ ثبت‌شده در خودِ منابع", True,
          "؛ ".join(stages.get("known_open_items", []))[:400])


def main():
    check_dates()
    check_topics()
    check_formula()
    check_against_old()
    check_source_conflicts()

    width = max(len(r["title"]) for r in RESULTS)
    prog_r = [r for r in RESULTS if r["id"][0] in "ABCD"]
    src_r = [r for r in RESULTS if r["id"][0] == "E"]
    fails = [r for r in prog_r if not r["ok"]]
    print()
    for r in RESULTS:
        mark = "PASS" if r["ok"] else "FAIL"
        print(f"  [{mark}] {r['id']:<3} {r['title']:<{width}}")
        if r["detail"]:
            for line in str(r["detail"]).split("\n")[:10]:
                print(f"           {line}")
    print(f"\n  کنترلِ برنامه: {len(prog_r) - len(fails)}/{len(prog_r)} پاس"
          + (f" — {len(fails)} شکست" if fails else ""))
    print(f"  تناقض/کاستیِ منابع: {len(src_r)} مورد گزارش شد")

    md = ["# گزارش کنترل برنامهٔ چتر نجات", "",
          "> ساخته‌شده با `rescue/scripts/check_program.py`. هر ردیف یا پاس است یا "
          "شکستِ گزارش‌شده؛ هیچ موردی پنهان نمی‌شود.", "",
          f"**کنترلِ برنامه: {len(prog_r) - len(fails)}/{len(prog_r)} پاس** · "
          f"**تناقضِ منابع: {len(src_r)} مورد**", "",
          "| # | کنترل | نتیجه | جزئیات |", "|---|---|---|---|"]
    for r in RESULTS:
        d = str(r["detail"]).replace("|", "\\|").replace("\n", "<br>")[:700]
        if r["id"][0] == "E":
            verdict = "⚠ تناقض" if not r["ok"] else "—"
        else:
            verdict = "✅ پاس" if r["ok"] else "❌ شکست"
        md.append(f"| {r['id']} | {r['title']} | {verdict} | {d} |")
    md += ["", "## آنچه باید انسان تصمیم بگیرد", "",
           "1. **«اسید و باز» (شیمی دوازدهم، مرحلهٔ ۶)** — عبارت بازه در هیچ فهرست "
           "عنوانِ کتاب یا ریپو نیست؛ صفحه‌اش حدس زده نشده و کل فصل آمده است.",
           "2. **۵ هفتهٔ بین ۲۴ اردیبهشت تا ۲۸ خرداد** — محتوا از ردیف ۱۲ "
           "پوستر (جامع) میآید؛ هفتههای بدون واحدِ شیمی با مرورِ همان درس "
           "پر میشود و باید تأیید شود.",
           "3. **جامع اول، چهارم و پنجم** تاریخ ندارند؛ با هفتهٔ نسبی ساخته شده‌اند.",
           "4. **زیست یازدهم فصل ۴ و فصل ۷** — ماتریس در هیچ ردیفی نیامده (B7).",
           "5. **مرحلهٔ ۱۱** — متن پوستر «فصل ۸ دوازدهم + جامع مباحث جانوری» است، "
           "ولی ساختارِ ماتریس فقط «فصل ۸ دوازدهم» را دارد؛ بخشِ «جامع» لحاظ نشده.",
           "6. **مرحلهٔ ۲، ریاضی** — پایهٔ دوازدهم فقط از ساختار آمده، نه از متن (B2).",
           "", "## آنچه دادهٔ قدیمی را باطل می‌کند", "",
           "**D2: ۱۱ بازهٔ ۱۳ بازهٔ فیزیکِ `load_profile.py` با عبارت خودِ پوستر "
           "نمی‌خوانند** (مثلاً مرحلهٔ ۴ قدیمی «تا ۳۲» بود، پوستر می‌گوید «تا ۳۷»؛ "
           "مرحلهٔ ۵ قدیمی «تا ۵۲» بود، پوستر می‌گوید «تا ۴۴»). هر دو عدد از "
           "فهرست عناوین کتاب درمی‌آیند. پیامد: هر سندی که روی آن بازه‌ها ساخته "
           "شده (از جمله `docs/04` و ادعای «۲۲۳۰ صفحه») باید دوباره حساب شود.",
           ""]
    (BASE / "docs" / "08-verification-report.md").write_text(
        "\n".join(md) + "\n", encoding="utf-8")
    print(f"  گزارش: rescue/docs/08-verification-report.md")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
