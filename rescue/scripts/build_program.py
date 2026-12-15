# -*- coding: utf-8 -*-
"""ساخت برنامهٔ چتر نجات — فقط از منابع خوانده‌شده، بدون اختراع.

منابع (هیچ‌کدام اختراعی نیستند):
  data/stages.json               تاریخ آزمون‌ها و پنجرهٔ هر مرحله  ← پوستر (فایل جدید)
  data/curriculum-matrix.json    فصل هر مرحله برای هر درس         ← پوستر (فایل جدید)
  data/curriculum-reference.json فصل‌ها، گفتارها و بازهٔ صفحهٔ کتاب ← ریپوی اصلی
  data/page-catalog.json         ۲۲۰ مدخل عنوان/صفحهٔ کتاب         ← ریپوی اصلی
  قاعدهٔ باکس (۲۷ باکس، ۴۷ ساعت، ۴۹۵ تست) از annual/scripts/build_data.py

قاعده‌ها:
  * تاریخ آزمون فقط از stages.json می‌آید؛ هیچ تاریخی از annual/data گرفته نمی‌شود.
  * عنوان هر باکس باید در دادهٔ کتاب موجود باشد؛ اگر نبود، ساخته نمی‌شود و گزارش می‌شود.
  * گفتار زیست هرگز شکسته نمی‌شود؛ صفحه‌ای حذف یا دوباره شمرده نمی‌شود.
"""
import json, re, sys, itertools
from pathlib import Path
from datetime import timedelta

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
import jdatetime

FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
          "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
DAYS = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه"]
DAY_HOURS = [8, 7, 9, 7, 9, 7]
DAY_TESTS = [70, 55, 100, 85, 100, 85]
BOOK = {("bio", 10): "b10", ("bio", 11): "b11", ("bio", 12): "b12",
        ("physics", 10): "p10", ("physics", 11): "p11", ("physics", 12): "p12",
        ("chem", 10): "c10", ("chem", 11): "c11", ("chem", 12): "c12",
        ("math", 10): "m10", ("math", 11): "m11", ("math", 12): "m12"}
GRADE = {10: "دهم", 11: "یازدهم", 12: "دوازدهم"}
SUBJ_FA = {"bio": "زیست", "physics": "فیزیک", "chem": "شیمی", "math": "ریاضی"}
# کلید ستون در ماتریس پوستر (با نیم‌فاصلهٔ عربی)
SUBJ_COL = {"bio": "زیست‌شناسی", "physics": "فیزیک", "chem": "شیمی", "math": "ریاضی"}


def fa(x):
    return str(x).translate(FA)


def jd(s):
    return jdatetime.date(*map(int, s.split("-")))


def date_label(d, year=False):
    return fa(d.day) + " " + MONTHS[d.month - 1] + (" " + fa(d.year) if year else "")


def load(name):
    return json.loads((BASE / "data" / name).read_text(encoding="utf-8"))


def split_n(items, n):
    """برش پیوسته و غیرتوالی؛ هیچ آیتمی حذف یا تکرار نمی‌شود."""
    k = len(items)
    if k == 0:
        return [[] for _ in range(n)]
    if k <= n:
        return [[items[i]] for i in range(k)] + [[] for _ in range(n - k)]
    q, r = divmod(k, n)
    out, pos = [], 0
    for i in range(n):
        sz = q + (1 if i < r else 0)
        out.append(items[pos:pos + sz])
        pos += sz
    return out


def split_pages(units, n, pages_of, allow_cut=False):
    """برش پیوسته بر اساس شمار صفحه تا بار هفته‌ها تقریباً برابر شود.
    `allow_cut=False` برای زیست است: گفتار هرگز شکسته نمی‌شود."""
    if n <= 1:
        return [units]
    if len(units) <= 1:
        if not (allow_cut and units):
            return [units] + [[] for _ in range(n - 1)]
        u = units[0]
        total = pages_of(u)
        out = []
        for i in range(n):
            a = u["start"] + round(total * i / n)
            b = u["start"] + round(total * (i + 1) / n) - 1
            out.append([dict(u, start=a, end=b)] if a <= b else [])
        return out
    total = sum(pages_of(u) for u in units)
    if total == 0:
        return split_n(units, n)
    out, pos, acc, taken = [], 0, 0, 0
    for i in range(n):
        target = total * (i + 1) / n
        j = pos
        while j < len(units) - (n - 1 - i) and acc + pages_of(units[j]) <= target:
            acc += pages_of(units[j])
            j += 1
        if j == pos and j < len(units):
            j += 1
            acc += pages_of(units[j - 1])
        out.append(units[pos:j])
        pos, taken = j, j
    if pos < len(units):
        out[-1].extend(units[pos:])
    return out


# ---------------------------------------------------------------- بارگذاری
stages_doc = load("stages.json")
matrix_doc = load("curriculum-matrix.json")
ref = load("curriculum-reference.json")
catalog_doc = load("page-catalog.json")
CATALOG = catalog_doc["rows"]
MATRIX = {r["stage"]: r for r in matrix_doc["rows"]}
STAGES = stages_doc["stages"]
COMP = stages_doc["comprehensive"]

# ------------------------------------------------------------ ابزار محتوا
def units_of(subject, grade, chapters):
    """همهٔ مدخل‌های کتابِ آن پایه که فصلشان در فهرست آمده، مرتب‌شده."""
    bk = BOOK[(subject, grade)]
    rows = [r for r in CATALOG if r["book"] == bk and r["chapter"] in chapters]
    return sorted(rows, key=lambda r: (r["chapter"], r["start"]))


def norm(s):
    return (s.replace("‌", "").replace("ي", "ی").replace("ك", "ک")
             .replace("ۀ", "ه").replace("ة", "ه").strip())


# ------------------------------------------------------------ ایندکس عناوین
# دو منبع عینی: مدخل‌های PAGE_CATALOG (عنوان/بازه) و کلیدواژه‌های صفحهدار
# SOURCE_QA (اثرانگشت ریپو). هیچ صفحه‌ای حدس زده نمی‌شود.
ANCHORS = load("heading-anchors.json")["rows"]
HEADINGS = {}
for _r in CATALOG:
    HEADINGS.setdefault(_r["book"], []).append(
        dict(page=_r["start"], end=_r["end"], title=_r["title"],
             chapter=_r["chapter"], src="catalog"))
for _r in ANCHORS:
    HEADINGS.setdefault(_r["book"], []).append(
        dict(page=_r["page"], end=None, title=_r["anchor"],
             chapter=None, src="anchor"))
for _bk in HEADINGS:
    # حذف هم‌عنوانِ تکراری روی یک صفحه
    _seen, _uniq = set(), []
    for h in sorted(HEADINGS[_bk], key=lambda x: (x["page"], x["src"])):
        k = (h["page"], norm(h["title"])[:6])
        if k in _seen:
            continue
        _seen.add(k)
        _uniq.append(h)
    HEADINGS[_bk] = _uniq

GRADE_WORD = {10: "دهم", 11: "یازدهم", 12: "دوازدهم"}


def clause_for(boundary, grade):
    """پوستر عبارتِ بازه را با پایهٔ خودش می‌نویسد:
    «دهم: تا ابتدای X / دوازدهم: از Y تا انتهای فصل». قیدِ همین پایه را جدا می‌کند."""
    parts = [p.strip() for p in boundary.split(" / ")]
    word = GRADE_WORD[grade]
    tagged = [p for p in parts if p.startswith(word + ":") or p.startswith(word + "؛")]
    if tagged:
        c = tagged[0]
        return c[len(word):].lstrip(":؛ ").strip()
    if any(p.split(":")[0].strip() in GRADE_WORD.values() for p in parts if ":" in p):
        return ""          # عبارت فقط برای پایهٔ دیگری آمده
    return boundary        # بدون پیشوند پایه → برای همه اعمال می‌شود


def find_heading(book, phrase):
    """عنوانِ داخل گیومه را در فهرست عناوینِ همان کتاب پیدا می‌کند.
    ۱) تطابق کامل  ۲) امتیازِ مشترکِ واژه‌ها (وزن‌دار) با آستانهٔ پوشش ۵۰٪."""
    hs = HEADINGS.get(book, [])
    p = norm(phrase)
    for h in hs:
        if norm(h["title"]) == p:
            return h, "exact"
    words = []
    for w in p.split():
        w = w.strip("،,؛;:.!؟?")
        if w.endswith("های"):
            w = w[:-3]
        elif w.endswith("ها"):
            w = w[:-2]
        if len(w) >= 3:
            words.append(w)
    if not words:
        return None, None
    total = sum(len(w) for w in words)
    best, best_score = None, 0
    for h in hs:
        t = norm(h["title"])
        score = sum(len(w) for w in words if w in t)
        if score > best_score or (score == best_score and score > 0 and best
                                  and len(t) > len(norm(best["title"]))):
            best, best_score = h, score
    if best and best_score >= 5 and best_score / total >= 0.5:
        return best, ("exact" if best_score == total else "fuzzy")
    return None, None


def resolve_boundary(boundary, subject, grade, chapters):
    """عبارت بازهٔ پوستر را به بازهٔ صفحه ترجمه می‌کند.
    خروجی: (cut | None، حل شد، یادداشت، شیوه)"""
    if not boundary:
        return None, True, "", "none"
    cl = clause_for(boundary, grade)
    if cl == "":
        return None, True, f"این عبارت برای پایهٔ {GRADE_WORD[grade]} نیست", "other-grade"
    book = BOOK[(subject, grade)]
    # بازهٔ صفحهٔ صریح (تنها جای ماتریس که شمارهٔ صفحه دارد)
    import re
    nums = r"[۰-۹0-9]+"
    m = re.search(r"(?:صفحه‌های|صفحات|ص)\s*(" + nums + r")\s*(?:تا|–|-)\s*(" + nums + r")", cl)
    if m:
        lo, hi = _fa_int(m.group(1)), _fa_int(m.group(2))
        return (lo, hi), True, f"شمارهٔ صفحهٔ خودِ پوستر: {fa(lo)}–{fa(hi)}", "explicit-pages"
    m = re.search("[«\"']([^»\"']+)[»\"']", cl)
    if not m:
        return None, False, f"عبارت بازه عنوانِ داخل گیومه ندارد: «{cl}»", "unresolved"
    phrase = m.group(1)
    h, kind = find_heading(book, phrase)
    if h is None:
        return None, False, f"عنوان «{phrase}» در فهرست عناوین کتاب {book} نیست", "unresolved"
    note_kind = "دقیق" if kind == "exact" else f"تطبیق با اختلاف عبارت («{h['title']}»)"
    if cl.startswith("تا ابتدای") or cl.startswith("تا ابتدا") or cl.startswith("تا قبل از"):
        # قاعدهٔ ریپو: صفحهٔ عنوان در بازهٔ قبلی می‌ماند (نگاه کنید به
        # «دما و گرما؛ ص۸۳–۱۰۳؛ قبل از تغییر حالت» در curriculum.py)
        return h["page"], True, f"تا صفحهٔ {fa(h['page'])} ({h['title']}) — {note_kind}", "end-at"
    if cl.startswith("از ابتدای") or (cl.startswith("از ") and "تا" in cl):
        start = h["page"]
        if "فصل" in cl.split("تا")[-1] or "کتاب" in cl:
            end = max(u["end"] for u in units_of(subject, grade, chapters))
            return (start, end), True, f"از صفحهٔ {fa(start)} تا {fa(end)} ({h['title']}) — {note_kind}", "range"
        return ("from", start), True, f"از صفحهٔ {fa(start)} ({h['title']}) — {note_kind}", "start-at"
    if cl.startswith("تا پایان") or cl.startswith("تا انتهای"):
        nxt = [x for x in HEADINGS[book] if x["page"] > h["page"]]
        end = nxt[0]["page"] if nxt else (h["end"] or h["page"])
        if h["end"] and (not nxt or h["end"] < nxt[0]["page"]):
            end = h["end"]
        return end, True, f"تا صفحهٔ {fa(end)} ({h['title']}) — {note_kind}", "end-at"
    return None, False, f"نحوهٔ برشِ «{cl}» ناشناخته است", "unresolved"


def _fa_int(s):
    return int(s.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")))


def apply_cut(units, cut):
    """برش با حفظ مرز واحد؛ واحدِ روی مرز کوتاه می‌شود، نه اینکه حذف شود."""
    if cut is None:
        return units
    if isinstance(cut, tuple) and cut and cut[0] == "from":
        lo = cut[1]
        return [dict(u, start=max(u["start"], lo)) for u in units if u["end"] >= lo]
    if isinstance(cut, tuple):
        lo, hi = cut
        out = []
        for u in units:
            a, b = max(u["start"], lo), min(u["end"], hi)
            if a <= b:
                out.append(dict(u, start=a, end=b))
        return out
    return [dict(u, end=min(u["end"], cut)) for u in units if u["start"] <= cut]


def page_union(units):
    """شمار صفحهٔ یکتا — مدخل‌های فیزیک صفحهٔ عنوانِ مشترک دارند."""
    ps = set()
    for u in units:
        ps.update(range(u["start"], u["end"] + 1))
    return len(ps)


def bio_units_for(grade, chapters):
    """گفتارهای کتاب (نه صفحهٔ خام) — گفتار هرگز شکسته نمی‌شود.
    قاعدهٔ ریپو: گفتارِ اول از صفحهٔ آغازِ فصل و گفتارِ آخر تا صفحهٔ پایانِ فصل
    کشیده می‌شود تا هیچ صفحه‌ای از فصل جا نیفتد."""
    out = []
    for ch in ref["bio"][str(grade)]["chapters"]:
        if ch["no"] not in chapters:
            continue
        gs = ch["goftars"]
        for i, g in enumerate(gs):
            first = ch["start"] if i == 0 else g["start"]
            end = gs[i + 1]["start"] - 1 if i + 1 < len(gs) else ch["end"]
            out.append(dict(grade=grade, chapter=ch["no"], chapter_title=ch["title"],
                            goftar=g["no"], title=g["title"],
                            start=first, end=end))
    return out


def topic_groups(units):
    """همان الگوریتم ریپو: سه بخش با بارِ برابر، فقط روی مرز فصل بُرش می‌خورد."""
    if len(units) == 2:
        return [[units[0]], [units[1]], units]
    if len(units) < 2:
        return split_n(units, 3)

    def score(cuts):
        a, b = cuts
        chunks = [units[:a], units[a:b], units[b:]]
        loads = [sum(u["end"] - u["start"] + 1 for u in ch) for ch in chunks]
        crossing = sum(units[i - 1]["chapter"] == units[i]["chapter"] for i in cuts)
        return (max(loads) - min(loads) + 2 * crossing, sum(x * x for x in loads), cuts)

    a, b = min(itertools.combinations(range(1, len(units)), 2), key=score)
    return [units[:a], units[a:b], units[b:]]


def bio_label(chunk):
    """برچسب روزِ زیست — دقیقاً سبک ریپو: نام گفتار + فصل + بازهٔ صفحه.

    اگر یک بخش بیش از دو فصل بگیرد (هفته‌های مرور/جامع)، به سبکِ اورجینالِ
    برنامهٔ ۴ تیر نوشته می‌شود: «دنیای زنده، گوارش، تنفس…؛ ص۱–۱۱۱» — نامِ
    فصل‌ها با ویرگول و یک بازه، نه فهرستِ «فصل ۱ و ۲ و ۳…».
    """
    if not chunk:
        return "مرور و تثبیت مباحث هفته‌های پیشین همین مرحله"
    chapters = {(u["grade"], u["chapter"]) for u in chunk}
    if len(chapters) > 2:
        names, seen = [], set()
        for u in sorted(chunk, key=lambda x: (x.get("grade") or 0, x["start"])):
            t = u.get("chapter_title")
            if t and t not in seen:
                seen.add(t)
                names.append(t)
        runs = page_runs(chunk)
        rng = "، ".join(f"ص {fa(a)}–{fa(b)}" for a, b in runs[:2])
        if len(runs) > 2:
            rng += "…"
        if names:
            # بودجه‌بندی تا بازهٔ صفحه همیشه جا شود (وگرنه trim کلش را حذف می‌کرد)
            head = ""
            for n in names:
                cand = f"{head}، {n}" if head else n
                if len(cand) + len(rng) + 2 > TOPIC_LIMIT - 1:
                    break
                head = cand
            if head:
                return f"{head}؛ {rng}"
            return f"{names[0]}؛ {rng}" if rng else names[0]
    by = {}
    for u in chunk:
        by.setdefault((u["grade"], u["chapter"]), []).append(u)
    parts = []
    for (grade, ch), us in by.items():
        gs = sorted(set(u["goftar"] for u in us))
        label = fa(gs[0]) if len(gs) == 1 else fa(gs[0]) + "–" + fa(gs[-1])
        names = " + ".join(u["title"] for u in us)
        title = us[0]["chapter_title"]
        text = names if len(by) == 1 else title
        parts.append(text + "؛ فصل " + fa(ch) + "، گفتار " + label
                     + "؛ ص " + fa(us[0]["start"]) + "–" + fa(us[-1]["end"]))
    full = " / ".join(parts)
    if len(full) > TOPIC_LIMIT - 1 and len(by) >= 2:
        # جا نمی‌شود → به‌جای بریدن و گذاشتن «…»، فشرده می‌شود (سبک اورجینال):
        # نامِ فصل‌ها با ویرگول + یک بازهٔ پیوسته.
        cnames = []
        for (g, ch), us in by.items():
            t = us[0].get("chapter_title")
            if t and t not in cnames:
                cnames.append(t)
        # هرگز min–max: اگر میان دو فصل شکاف باشد، صفحه‌ای که در برنامه
        # نیست داخل بازه نمی‌آید (همان باگی که در scope_title رفع شد).
        runs = page_runs(chunk)
        rng = "، ".join(f"ص {fa(a)}–{fa(b)}" for a, b in runs[:2])
        if len(runs) > 2:
            rng += "…"
        return "، ".join(cnames) + "؛ " + rng
    return full


def bio_subject(chunk):
    grades = sorted(set(u["grade"] for u in chunk))
    if not grades:
        return "مرور"
    return "زیست " + " و ".join(GRADE[g] for g in grades)


def chem_runs(units, note_start="", note_end=""):
    """واحدهای شیمی را به سه روز می‌برد و دویدنِ پیوستهٔ هم‌عنوان را یکی می‌کند."""
    pages = []
    for u in units:
        pages.extend((u["grade"], p) for p in range(u["start"], u["end"] + 1))

    def title_of(grade, p):
        for c in ref["chemistry"][str(grade)]["chapters"]:
            if c["start"] <= p <= c["end"]:
                return c["title"]
        return None

    chunks = split_n(pages, 3)
    out = []
    for i, ch in enumerate(chunks):
        runs = []
        for g, p in ch:
            t = title_of(g, p)
            if t is None:
                continue
            if runs and runs[-1][0] == g and runs[-1][3] == t and runs[-1][2] + 1 == p:
                runs[-1][2] = p
            else:
                runs.append([g, p, p, t])
        # سبک اورجینال: نام‌ها با ویرگول + بازه، نه «a؛ ص x / b؛ ص y»
        names, seen = [], set()
        for _, a, b, t in runs:
            if t not in seen:
                seen.add(t)
                names.append(t)
        rngs = [f"ص {fa(a)}" + (f"–{fa(b)}" if a != b else "")
                for _, a, b, _ in runs]
        note = (note_start if i == 0 and note_start else "") + \
               ("؛ " if i == 0 and note_start and note_end else "") + \
               (note_end if i == 2 and note_end else "")
        rng = "، ".join(rngs[:2]) + ("…" if len(rngs) > 2 else "")
        # بودجه‌بندی: بازهٔ صفحه همیشه باید جا شود — وگرنه trim_topic کلش را
        # حذف می‌کرد و موضوعِ بدون «ص ...» می‌شد (۴۶ مورد).
        head = ""
        for n in names:
            cand = f"{head}، {n}" if head else n
            tail = ("؛ " + rng) if rng else ""
            if note:
                tail += "؛ " + note
            if len(cand) + len(tail) > TOPIC_LIMIT - 1:
                break
            head = cand
        if not head:
            head = names[0] if names else ""
        text = f"{head}؛ {rng}" if head and rng else (head or rng)
        if note:
            text += "؛ " + note
        grades = sorted(set(r[0] for r in runs))
        subj = "شیمی " + " و ".join(GRADE[g] for g in grades) if grades else "شیمی"
        out.append((subj, text))
    return out or [("شیمی", "")]


def unit_title(u):
    return f"{u['title']}؛ ص {fa(u['start'])}" + (f"–{fa(u['end'])}" if u["start"] != u["end"] else "")


def page_runs(us):
    """بازه‌های پیوستهٔ صفحه — هرگز روی شکافِ فصل پرش نمی‌کند.

    واحدهایی که صفحهٔ مشترک دارند (قانونِ فیزیک) یکی می‌شوند؛ فاصلهٔ
    واقعی (مثلاً فصل ۴ که در برنامه نیست) باقی می‌ماند.
    """
    out = []
    for a, b in sorted((u["start"], u["end"]) for u in us):
        if out and a <= out[-1][1] + 1:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def group_title(us):
    """عنوانِ یک گروه به سبکِ اورجینال: نام‌ها با ویرگول + یک بازهٔ صفحه.

    اورجینال هرگز «a؛ ص ۱–۱۰ / b؛ ص ۱۱–۲۳» نمی‌نویسد؛ می‌نویسد:
    «حرکت بر خط راست؛ مکان، جابه‌جایی، سرعت، شتاب و حرکت با سرعت ثابت؛ ص ۱–۱۵».
    هم کوتاه‌تر است هم خوانا — و دیگر به سقفِ ۸۵ کاراکتر نمی‌خورد.
    """
    if not us:
        return ""
    names, seen = [], set()
    for u in sorted(us, key=lambda x: (x.get("grade") or 0, x["start"])):
        t = u.get("title")
        if t and t not in seen:
            seen.add(t)
            names.append(t)
    runs = page_runs(us)
    rng = "، ".join(f"ص {fa(a)}–{fa(b)}" for a, b in runs[:2])
    if len(runs) > 2:
        rng += "…"
    # بودجه‌بندی: نام‌ها تا جایی اضافه می‌شوند که «؛ بازه» هم جا شود؛
    # وگرنه خودِ trim_topic می‌برد و بازهٔ صفحه خراب می‌شود.
    head = ""
    for n in names:
        cand = f"{head}، {n}" if head else n
        if len(cand) + len(rng) + 2 > TOPIC_LIMIT - 1:
            break
        head = cand
    if not head:
        head = names[0] if names else ""
    if not head:
        return rng
    return f"{head}؛ {rng}" if rng else head


def combo_title(units, scope):
    """باکسِ «ترکیبی» به سبکِ اورجینال: نامِ موضوع‌ها با ویرگول + یک بازه.

    اورجینال (برنامهٔ ۴ تیر): «مرور ریاضی سه پایه؛ مفاهیم و خطاهای ثبت‌شده» و
    «دنیای زنده، گوارش، تنفس…؛ ص۱–۱۱۱» — هرگز «فصل ۱ و ۲ و ۳ و ۴ و ۵ و ۶ و ۷».
    """
    if not units:
        return "ترکیبی"
    runs = page_runs(units)
    rng = "، ".join(f"ص {fa(a)}–{fa(b)}" for a, b in runs[:2])
    if len(runs) > 2:
        rng += "…"
    titles, seen = [], set()
    for u in sorted(units, key=lambda x: (x.get("grade") or 0, x["start"])):
        t = u.get("title")
        if t and t not in seen:
            seen.add(t)
            titles.append(t)
    if not titles:
        return ("ترکیبی؛ " + scope) if scope else "ترکیبی"
    if len(titles) <= 2:
        return f"ترکیبی؛ {'، '.join(titles)}؛ {rng}"
    # زیاد است → اورجینال فقط نامِ اصلی را می‌گذارد؛ فهرستِ بلند «شلخته» می‌شود
    return (f"ترکیبی؛ مرور {titles[0]}، {titles[1]} و…؛ {rng}"
            if len(titles) > 3 else
            f"ترکیبی؛ مرور {'، '.join(titles)}؛ {rng}")


def scope_title(units, subject, grade=None):
    """عنوانِ دامنهٔ هفته — به تفکیک پایه، تا فصلِ دو پایه با هم قاطی نشود.

    اگر صفحه‌ها پیوسته نباشند (فصلی در میانه حذف شده)، به‌جای «کمینه–بیشینه»
    بازه‌های واقعی نوشته می‌شود تا دانش‌آموز صفحه‌ای را که در برنامه نیست
    نخواند.
    """
    if not units:
        return ""
    by = {}
    for u in units:
        by.setdefault(u.get("grade"), []).append(u)
    parts = []
    for g in sorted(by, key=lambda x: (x is None, -(x or 0))):
        us = by[g]
        head = (f"ریاضی {GRADE[g]}؛ " if g else "ریاضی؛ ") if subject == "math" \
            else f"{SUBJ_FA[subject]} {GRADE[g] if g else ''}؛ "
        runs = page_runs(us)
        if len(runs) == 1:
            chaps = sorted(set(u["chapter"] for u in us))
            name = ref_name(subject, g, chaps) if g else ""
            tail = (f"فصل {' و '.join(fa(c) for c in chaps)}؛ "
                    f"ص {fa(runs[0][0])}–{fa(runs[0][1])}")
            parts.append(head + (name + "؛ " if name else "") + tail)
        else:
            # شکاف هست → هر پیوستگی با فصلِ خودش، با « / » تا هرس هم بتواند ببردش
            segs = []
            by_ch = {}
            for u in us:
                by_ch.setdefault(u["chapter"], []).append(u)
            for ch in sorted(by_ch):
                for a, b in page_runs(by_ch[ch]):
                    segs.append(f"فصل {fa(ch)}؛ ص {fa(a)}–{fa(b)}")
            parts.append(head + " / ".join(segs))
    return " / ".join(parts)


def ref_name(subject, grade, chaps):
    if subject not in ("bio", "physics", "chem") or not grade:
        return ""
    key = {"bio": "bio", "physics": "physics", "chem": "chemistry"}[subject]
    cs = [c for c in ref[key][str(grade)]["chapters"] if c["no"] in chaps]
    if not cs:
        return ""
    return " و ".join(c["title"] for c in cs)


TOPIC_LIMIT = 85       # حداکثر نویسهٔ برچسبِ موضوع: ۳ خط در جعبه + یک خط دستور
                       # مطالعه، دقیقاً در ارتفاعِ ثابتِ ردیفِ قالب (۳۱٫۸/۲۵٫۸ میلی‌متر)


def trim_topic(t, limit=TOPIC_LIMIT):
    """کوتاه‌کردنِ برچسبِ موضوع روی مرزِ بخش — هرگز وسطِ بازهٔ صفحه نمی‌بُرد.

    ترتیب: بخش‌های «/» → داخلِ یک بخش، فقط عنوان و بازهٔ صفحه نگه داشته می‌شود.
    """
    if not t or len(t) <= limit:
        return t
    segs = [s for s in t.split(" / ") if s]
    out = []
    for s in segs:
        if len(" / ".join(out + [s])) <= limit - 1:
            out.append(s)
        else:
            break
    if out and len(out) < len(segs):
        return " / ".join(out) + " …"
    if out and len(out) == len(segs) == 1:
        parts = [x for x in out[0].split("؛ ") if x]
        if len(parts) >= 2:
            head = f"{parts[0]}؛ {parts[-1]}"
            if len(head) <= limit - 1:
                return head + " …"
    # آخرین راه: هرگز وسطِ بازهٔ صفحه نبر — «ص ۳۹–۴۳» نباید «ص ۳۹–…» شود.
    cut = t[:limit - 1]
    m = re.search(r"ص\s*[۰-۹]+\s*[–-]\s*[۰-۹]*$", cut)
    if m:
        cut = cut[:m.start()].rstrip("؛، ")
    elif re.search(r"ص\s*[۰-۹]*$", cut):
        cut = re.sub(r"؛?\s*ص\s*[۰-۹]*$", "", cut).rstrip("؛، ")
    return cut.rstrip() + "…"


def box(s, t, d, h, n=0, review=False, src=None):
    b = dict(subject=s, topic=trim_topic(t), detail=d, hours=h, tests=n)
    if review:
        b["review"] = True
    if src:
        b["source"] = src
    return b


# --------------------------------------------------------- پنجرهٔ هفته‌ها
def build_calendar():
    """تاریخ‌ها فقط از stages.json؛ هیچ تاریخی +۱۴ ساخته نمی‌شود."""
    # مراحل ۱ تا ۱۲ + جامع‌های تاریخ‌دار (جامع دوم و سوم) — همه از پوستر
    dated = [s for s in STAGES if s["date_jalali"]]
    dated += [dict(no=c["no"], date_label=c["label"], date_jalali=c["date_jalali"],
                   window_label=None, window_jalali=None, next_date_label=None,
                   panel_text=c["text"], confidence=c["confidence"],
                   uncertainty_note=c.get("uncertainty_note"))
              for c in COMP if c["date_jalali"]]
    dated.sort(key=lambda s: s["date_jalali"])
    exams, prev = [], None
    for s in dated:
        target = jd(s["date_jalali"])
        assert target.weekday() == 6, (s["date_jalali"], target.weekday())
        if prev is None:
            start = jd(s["window_jalali"][0]) if s.get("window_jalali") else None
        else:
            start = prev + timedelta(days=1)
        weeks = 0 if start is None else (target - start).days // 7 + 1
        if start is not None:
            assert (target - start).days % 7 == 6, (s["date_jalali"], (target - start).days)
        exams.append(dict(stage=s["no"], date=s["date_jalali"], label=s["date_label"],
                          start=start.isoformat() if start else None, weeks=weeks,
                          panel=s.get("panel_text"), confidence=s["confidence"]))
        prev = target
    # جامع‌های بی‌تاریخ
    for c in COMP:
        if c["date_jalali"]:
            continue
        exams.append(dict(stage=None, date=None, label=c["label"], start=None,
                          weeks=2, panel=c["text"], confidence=c["confidence"],
                          undated=True))
    return exams


# ------------------------------------------------------------ ساخت هفته
def names_only(topic):
    """هفته‌های مرور/جامع: نامِ موضوع‌ها می‌ماند، بازهٔ صفحه حذف می‌شود.

    سبک اورجینال (برنامهٔ ۴ تیر): «جبر، معادله، مجموعه و دنباله» — نه
    «مجموعه…؛ ص ۱–۷ / متمم…؛ ص ۸–۱۳ / الگو…؛ ص ۱۴–۲۰ …».
    """
    parts = [p.strip() for p in topic.split(" / ")]
    if len(parts) <= 2 and "…" not in topic:
        return topic
    out = []
    for p in parts:
        p = re.sub(r"؛?\s*ص\s*[۰-۹]+\s*[–-]\s*[۰-۹]+…?$", "", p).strip("؛ ")
        p = re.sub(r"؛?\s*ص\s*[۰-۹]+…?$", "", p).strip("؛ ")
        if p and p not in out:
            out.append(p)
    return "، ".join(out[:5]) + ("…" if len(out) > 5 else "")


def week_content(subject, stage_no, week_units, review=False, note_start="", note_end=""):
    """موضوع هر باکس از واحدهای همان هفته — بدون اختراع عنوان."""
    if not week_units:
        # مرحله‌ای با واحدِ کمتر از شمار هفته‌ها: هفتهٔ خالی = مرور، نه اختراع
        rev = "مرور و تثبیت مباحث هفته‌های پیشین همین مرحله"
        if subject == "physics":
            return [("فیزیک", rev)] * 5 + [("فیزیک", "ترکیبی؛ " + rev)]
        # برچسبِ هفتهٔ خالی باید نامِ خودِ درس بماند نه «مرور» — وگرنه ترتیبِ
        # روز (C3) در هفتهٔ خالیِ جامع دوم می‌شکند.
        if subject == "bio":
            return [("زیست", rev)] * 3
        if subject == "chem":
            return [("شیمی", rev)] * 3
        return [rev, rev, rev, rev, rev, "ترکیبی؛ " + rev]
    if subject == "bio":
        chunks = topic_groups(week_units)
        # اگر هفته به سه بخش نرسد، بخشِ خالی مرور است — ولی برچسبِ درس باید
        # «زیستِ همان پایه» بماند تا الگوی روزِ برنامه به هم نریزد.
        wk = sorted(set(u["grade"] for u in week_units if u.get("grade")))
        label = ("زیست " + " و ".join(GRADE[g] for g in wk)) if wk else "زیست"
        out = []
        for c in chunks:
            out.append((bio_subject(c), bio_label(c)) if c else
                       (label, "مرور و تثبیت مباحث همان هفته "
                               "(مبحثِ این هفته به سه بخش نمی‌رسد)"))
        while len(out) < 3:
            out.append((label, "مرور و تثبیت مباحث همان هفته"))
        return out[:3]
    if subject == "chem":
        out = chem_runs(week_units, note_start, note_end)
        if review:
            out = [(s, names_only(t)) for s, t in out]
        return out
    # physics / math: ۶ باکس = درسنامه + ۵ تست
    #
    # قاعدهٔ اورجینال (plan.json): درسنامه «بخشِ اولِ هفته» است نه کلِ هفته، و
    # باکسِ ترکیبی نامِ موضوعها را با ویرگول می‌نویسد نه «فصل ۱ و ۲ و ۳…».
    g = week_units[0].get("grade") if week_units else None
    scope = scope_title(week_units, subject, g)
    groups = split_n(week_units, 4)
    tests = [group_title(grp) if grp else "" for grp in groups]
    if not any(tests):
        tests = [""] * 4
    if review:
        tests = [names_only(t) for t in tests]
    # درسنامه = باریک‌ترین بخشِ واقعیِ هفته (اولین گروهِ پُر)، نه کلِ دامنه
    fi = next((i for i, t in enumerate(tests) if t), None)
    first = (tests[fi] if fi is not None else None) or scope or "مرور مباحث هفته"
    if review:
        first = "مرور " + first if not first.startswith("مرور") else first
    combo = combo_title(week_units, scope)
    # گروهِ خالی و تکرارِ متوالی هرگز: اگر هفته به ۴ گروه نرسد، جای خالی با
    # «ترکیبی/مرور»ِ متمایز پر می‌شود — نه کپیِ گروهِ قبلی (باگ: دوشنبهٔ ریاضی
    # دو بار «مفهوم مشتق؛ ص ۶۵–۷۶» با یک توضیح).
    # «ترکیبی» خودِ آخرِ فهرست است؛ پس رفعِ تکرار باید علیهِ آن هم انجام
    # شود وگرنه چهارشنبه دو بار «ترکیبی؛ …» می‌گیرد (باگِ ۳ موردی).
    # «مرور» دوبار پیشوند نشود: در حالت مرور، first از قبل «مرور …» است
    fb = [(first if first.startswith("مرور") else "مرور " + first),
          scope or "مرور مباحث هفته", "مرور جامع مباحث هفته"]
    out, used = [], {combo}
    # واحدِ هر باکسِ تست؛ متنِ جایگزینِ «مرور» برچسبِ کلِ هفته را می‌گیرد
    tunits = list(groups)
    for i, t in enumerate(tests):
        if not t or t in used:
            t = next((f for f in fb if f not in used), fb[-1])
            tunits[i] = None
        out.append(t)
        used.add(t)
    tests = out
    while len(tests) < 4:
        t = next((f for f in fb if f not in used), combo)
        tests.append(t)
        tunits.append(None)
        used.add(t)
    tests.append(combo)
    texts = [first] + tests[:4] + [tests[4]]
    if subject == "math":
        return texts
    # فیزیک: برچسبِ هر باکس از پایهٔ واحدِ همان باکس است — قبلاً همه با پایهٔ
    # اولِ مرحله برچسب می‌خوردند و محتوای فصل‌های دهم با «فیزیک دوازدهم» چاپ
    # می‌شد (گزارش کاربر: «فیزیک دهم اصلاً در برنامه نیست»).
    def _plabel(us):
        gs = sorted({u.get("grade") for u in (us or []) if u.get("grade")})
        return ("فیزیک " + " و ".join(GRADE[x] for x in gs)) if gs else "فیزیک"
    funits = [(groups[fi] if fi is not None else None)] + tunits[:4] + [week_units]
    week_l = _plabel(week_units)
    return [(_plabel(u) if u else week_l, t) for u, t in zip(funits, texts)]


def make_week(wi, start, content, review=False):
    """یک هفتهٔ کامل: ۶ روز مطالعه + جمعهٔ آزمون، دقیقاً با قاعدهٔ ریپو."""
    days = []
    for di in range(6):
        n = di // 2
        first = start + timedelta(days=wi * 7) if start else None
        if di % 2 == 0:
            s, t = content["bio"][n]
            study = box(s, t, "مرور متن، شکل‌ها و نکات نشان‌دار" if review
                        else "مطالعهٔ دقیق متن، شکل‌ها و قیدهای کتاب", 1)
            bt = [box(s, t, "۲۰ تست آموزشی + تحلیل همهٔ گزینه‌ها", 2, 20),
                  box(s, t, "۲۰ تست تکمیلی + تحلیل و ثبت خطا", 2, 20)]
            mt = [box("ریاضی", content["math"][i],
                      ("غیرزمان‌دار" if n == 0 else "ترجیحاً زمان‌دار") + "؛ ۳۰ تست + تحلیل", 2, 30)
                  for i in ([1] if n == 0 else [n * 2, n * 2 + 1])]
            if n == 0:
                mt.insert(0, box("ریاضی", content["math"][0],
                                 "۱ ساعت مرور درسنامه و مثال‌های اصلی" if review
                                 else "۱ ساعت درسنامه و مثال‌های اصلی", 1))
            bs = [study, mt[0], bt[0], mt[1], bt[1]]
        else:
            ph = content["physics"]
            pt = []
            for i in ([1] if n == 0 else [n * 2, n * 2 + 1]):
                ps_, tx_ = ph[i]
                pt.append(box(ps_, tx_,
                              ("غیرزمان‌دار" if n == 0 else "ترجیحاً زمان‌دار") + "؛ ۳۰ تست + تحلیل", 2, 30))
            if n == 0:
                ps_, tx_ = ph[0]
                pt.insert(0, box(ps_, tx_,
                                 "۲ ساعت مرور درسنامه و مثال‌ها" if review
                                 else "۲ ساعت درسنامه و مثال؛ تنها درسنامهٔ هفته", 2))
            s, t = content["chem"][n]
            bs = [pt[0],
                  box(s, t, "۱ ساعت مرور متن، شکل و تمرین‌ها" if review
                      else "۱ ساعت متن کتاب، شکل و خودرابیازمایید", 1),
                  pt[1],
                  box(s, t, "۲۵ تست مرتبط + تحلیل کامل", 2, 25)]
        if start is None:
            d_date, d_iso = "روز " + fa(wi * 7 + di + 1) + "؛ تاریخ اعلام نشده", None
        else:
            d_date = date_label(first + timedelta(days=di))
            d_iso = (first + timedelta(days=di)).isoformat()
        days.append(dict(
            week=wi + 1, day=di, name=DAYS[di],
            date=d_date, iso=d_iso,
            boxes=bs,
            hours=sum(b["hours"] for b in bs),
            tests=sum(b["tests"] for b in bs)))
    assert [d["hours"] for d in days] == DAY_HOURS, [d["hours"] for d in days]
    assert [d["tests"] for d in days] == DAY_TESTS, [d["tests"] for d in days]
    return days


_NUM = r"[۰-۹0-9]"


def parse_dars(text):
    """«درس‌های ۲ و ۳ فصل ۱ یازدهم» / «درس ۱ فصل ۱ یازدهم» را می‌خواند.
    وقتی پوستر درس را محدود می‌کند، کل فصل شمرده نمی‌شود."""
    import re
    out = {}
    if not text:
        return out
    for m in re.finditer(r"درس‌های\*?\s*(" + _NUM + r"+)\s*و\s*(" + _NUM +
                         r"+)\s*فصل\s*(" + _NUM + r"+)\s*(دهم|یازدهم|دوازدهم)", text):
        a, b, ch, g = m.groups()
        out[(rev_grade(g), _fa_int(ch))] = sorted({_fa_int(a), _fa_int(b)})
    for m in re.finditer(r"درس\*?\s*(" + _NUM + r"+)\s*فصل\s*(" + _NUM +
                         r"+)\s*(دهم|یازدهم|دوازدهم)", text):
        a, ch, g = m.groups()
        out.setdefault((rev_grade(g), _fa_int(ch)), []).append(_fa_int(a))
    return {k: sorted(set(v)) for k, v in out.items()}


def rev_grade(w):
    return {v: k for k, v in GRADE_WORD.items()}[w]


def stage_units(stage_no, subject):
    """واحدهای یک مرحله برای یک درس، همراه با عبارت بازه و یادداشت."""
    row = MATRIX.get(stage_no)
    col = SUBJ_COL[subject]
    if row is None or col not in row:
        return [], None, "", "", False
    cell = row[col]
    cbg = cell.get("chapters_by_grade")
    boundary = cell.get("boundary") or ""
    text = cell.get("text") or ""
    dars = parse_dars(text)
    notes, content_notes = [], []
    if not cbg:  # «جامع پایهٔ دوازدهم» و مانند آن
        grade = 12
        if subject == "math":
            chaps = list(range(1, 8))
        else:
            key = {"bio": "bio", "physics": "physics", "chem": "chemistry"}[subject]
            chaps = [c["no"] for c in ref[key][str(grade)]["chapters"]]
        units = bio_units_for(grade, chaps) if subject == "bio" \
            else units_of(subject, grade, chaps)
        for u in units:
            u["grade"] = grade
        return (units, grade, "",
                "جامع پایهٔ دوازدهم (پوستر فهرست فصل نداده؛ کل پایهٔ دوازدهم)",
                True, "")
    units, grades = [], []
    for g_s, chs in sorted(cbg.items(), key=lambda kv: -int(kv[0])):
        grade = int(g_s)
        grades.append(grade)
        for ch in chs:
            if subject == "bio":
                us = bio_units_for(grade, [ch])
            else:
                us = units_of(subject, grade, [ch])
            # پوستر گاهی درس را تنگ‌تر از فصل می‌گوید
            if (grade, ch) in dars and subject in ("math", "physics") and us \
                    and "unit" in us[0]:
                want = dars[(grade, ch)]
                picked = [u for u in us if u.get("unit") in want]
                if picked:
                    notes.append(f"{GRADE[grade]} فصل {fa(ch)}: پوستر درس "
                                 + " و ".join(fa(w) for w in want)
                                 + " را خواسته؛ کل فصل شمرده نشد")
                    us = picked
            if boundary:
                cut, ok, note, kind = resolve_boundary(boundary, subject, grade, [ch])
                if ok and cut is not None:
                    us = apply_cut(us, cut)
                    if note and kind != "other-grade":
                        notes.append(f"{GRADE[grade]}: {note}")
                        if kind in ("end-at", "start-at", "range", "explicit-pages"):
                            content_notes.append(note)
                elif not ok:
                    notes.append(f"{GRADE[grade]}: بازه حل نشد — «{boundary}» ({note})")
            for u in us:
                u["grade"] = grade
            units.extend(us)
    primary = grades[0] if grades else 12
    return units, primary, boundary, "؛ ".join(notes), False, "؛ ".join(content_notes)


def main():
    exams = build_calendar()
    total_weeks = sum(e["weeks"] for e in exams if not e.get("undated"))
    assert total_weeks == 28, total_weeks  # همان عدد خودِ پوستر

    programs = []
    for e in exams:
        item = dict(stage=e["stage"], date=e["date"], label=e["label"],
                    start=e["start"], weeks=e["weeks"],
                    undated=e.get("undated", False),
                    panel=e.get("panel"), confidence=e.get("confidence"),
                    notes=[], days=[], scopes=[])
        # پوستر هر سلول را با پنجرهٔ خودش برچسب زده («۲۰ آذر تا ۴ دی» روی
        # سلول‌های مرحلهٔ ۱)؛ پس پنجرهٔ منتهی به آزمونِ مرحلهٔ N محتوای ردیف
        # N−1 را دارد و ردیف ۱۲ (جامع) به پنجرهٔ جامع دوم (stage=13) می‌رسد.
        # قبلاً ردیف N به پنجرهٔ N می‌رفت — یک مرحله جلوتر — و ردیف ۱ هرگز
        # برنامه‌ریزی نمی‌شد (گزارش کاربر: «دی ماه باید دهم باشد»).
        mrow = (e["stage"] - 1) if e["stage"] else None
        row = MATRIX.get(mrow) if mrow else None
        if e["weeks"] == 0:
            item["notes"].append(
                "برگِ مطالعه ندارد: طبق پوستر، مرحلهٔ ۱ نقطهٔ صفر است و دورهٔ مطالعهٔ "
                "قبلی ندارد؛ اولین برگ از ۲۱ آذر شروع می‌شود.")
            programs.append(item)
            continue
        if row is None:
            item["notes"].append(
                "محتوای این آزمون در پوستر نیست؛ برگهای مرور جامع از روی فصل‌های کتاب "
                "ساخته شده و باید تأیید شود.")
            item["review_only"] = True

        start = jd(e["start"]) if e.get("start") else None
        # ۱) جمع‌آوری واحد هر درس برای کل مرحله
        per_subject = {}
        for subj in ["bio", "physics", "chem", "math"]:
            if row is None:
                units, grade, boundary, note, rev, cnote = all_units_for_review(subj)
            else:
                units, grade, boundary, note, rev, cnote = stage_units(mrow, subj)
            per_subject[subj] = dict(units=units, grade=grade, boundary=boundary,
                                     note=note, content_note=cnote, review=rev)
            item["scopes"].append(dict(
                subject=subj, grade=grade, boundary=boundary, note=note,
                units=len(units),
                pages=page_union(units),
                ranges=sorted({(u.get("grade"), u["start"], u["end"]) for u in units}),
                titles=sorted(set(u["title"] for u in units))[:12]))
        if e["stage"] == 13:
            # جامع دوم (stage=13): ردیف ۱۲ پوستر = «جامع کل کتاب» — به سبکِ
            # اورجینالِ برنامه‌های جامع (نامِ موضوع‌ها، نه بازهٔ صفحه)
            for subj in per_subject:
                per_subject[subj]["review"] = True
        # ۲) تقسیم واحد میان هفته‌های مرحله
        n = e["weeks"]
        week_units = {s: split_pages(per_subject[s]["units"], n,
                                     lambda u: u["end"] - u["start"] + 1,
                                     allow_cut=(s != "bio"))
                      for s in per_subject}
        for wi in range(n):
            content = {}
            for subj in per_subject:
                wu = week_units[subj][wi] if wi < len(week_units[subj]) else []
                ns = per_subject[subj]["content_note"] if wi == 0 else ""
                content[subj] = week_content(subj, mrow, wu,
                                             per_subject[subj]["review"], ns, "")
            days = make_week(wi, start, content, per_subject["bio"]["review"])
            item["days"].extend(days)
            # بازهٔ صفحهٔ هر هفته — برای کنترلِ «صفحه‌ای حذف یا دوباره شمرده نشود»
            item.setdefault("week_ranges", {})
            for subj in per_subject:
                wu = week_units[subj][wi] if wi < len(week_units[subj]) else []
                item["week_ranges"].setdefault(subj, []).append(
                    [[u.get("grade"), u["start"], u["end"]] for u in wu])
            item["week_meta"] = item.get("week_meta", [])
            if wi == 0 or True:
                pass
        # متادیتای هفته
        metas = []
        for wi in range(n):
            if start is None:
                metas.append(dict(label=f"هفتهٔ نسبی {fa(wi + 1)}",
                                  date_range="تاریخ اعلام نشده",
                                  friday=f"جمعهٔ هفتهٔ {fa(wi + 1)}"))
            else:
                first = start + timedelta(days=wi * 7)
                metas.append(dict(
                    label=f"هفتهٔ {fa(wi + 1)}",
                    date_range=date_label(first) + " تا "
                               + date_label(first + timedelta(days=6), True),
                    friday=date_label(first + timedelta(days=6))))
        item["week_meta"] = metas
        # ۳) قاعده
        for d in item["days"]:
            assert d["hours"] == DAY_HOURS[d["day"]]
            assert d["tests"] == DAY_TESTS[d["day"]]
        assert sum(d["hours"] for d in item["days"]) == 47 * n
        assert sum(d["tests"] for d in item["days"]) == 495 * n
        programs.append(item)

    out = dict(
        meta=dict(
            source_dates="rescue/data/stages.json (پوستر — فایل جدید)",
            source_topics="rescue/data/curriculum-matrix.json (پوستر — فایل جدید)",
            source_pages="rescue/data/page-catalog.json + curriculum-reference.json (ریپوی اصلی)",
            formula="۲۷ باکس / ۴۷ ساعت / ۴۹۵ تست در هر هفته — از annual/scripts/build_data.py",
            dated_exams=sum(1 for p in programs if p["date"]),
            undated_exams=sum(1 for p in programs if not p["date"]),
            weekly_sheets=sum(p["weeks"] for p in programs if p["date"]),
            note="هیچ تاریخی از annual/data استفاده نشده است."),
        programs=programs)
    (BASE / "data" / "program.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"dated={out['meta']['dated_exams']} undated={out['meta']['undated_exams']} "
          f"weeks={out['meta']['weekly_sheets']}")
    for p in programs:
        print(f"  {p['label']:<16} stage={p['stage']} weeks={p['weeks']} days={len(p['days'])}")


def all_units_for_review(subj):
    """مرور جامع: همهٔ فصل‌های هر سه پایه — فقط از روی دادهٔ کتاب."""
    units = []
    for grade in (10, 11, 12):
        if subj == "bio":
            chaps = [c["no"] for c in ref["bio"][str(grade)]["chapters"]]
            us = bio_units_for(grade, chaps)
        else:
            key = {"physics": "physics", "chem": "chemistry", "math": None}[subj]
            if subj == "math":
                chaps = list(range(1, 8))
            else:
                chaps = [c["no"] for c in ref[key][str(grade)]["chapters"]]
            us = units_of(subj, grade, chaps)
        for u in us:
            u["grade"] = grade
        units.extend(us)
    return units, None, "", "مرور جامع سه پایه (همهٔ فصل‌های کتاب)", True, ""


if __name__ == "__main__":
    main()
