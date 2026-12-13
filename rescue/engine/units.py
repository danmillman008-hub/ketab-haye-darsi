"""تبدیل هر (مرحله، درس) به یک فهرست مرتبِ «واحد محتوایی» با عنوان و بازهٔ صفحه.

چرا این لایه لازم است
---------------------
`data/curriculum-matrix.json` فقط می‌گوید «کدام فصل». برای نوشتن برگ هفتگی
به چیزی دقیق‌تر نیاز داریم: یک ردیف مرتب از تکه‌های خواندنی که بتوان بین
باکس‌های یک هفته پخش کرد، بی‌آنکه صفحه‌ای گم شود یا دوبار شمرده شود.

سه منبع، سه قانون
-----------------
* **زیست**: گفتارهای کتاب (`curriculum-reference.json` → `chapters[].goftars`)
  عنوان واقعی دارند. واحد = گفتار.
* **ریاضی**: جدول فصل→صفحه در ریپو نیست؛ `math.segments_by_grade` هست که
  موضوع + بازه دارد. واحد = segment، و فصل از روی هم‌پوشانی بازه پیدا می‌شود.
* **فیزیک/شیمی**: فقط عنوان فصل داریم. واحد = فصل، مگر آنکه پوستر خودش
  مرز گذاشته باشد («تا ابتدای …») — همان جدول‌های `PHYS_SUBRANGE` و
  `CHEM_SUBRANGE` که در `scripts/load_profile.py` هم مرجع‌اند.

قانون سخت: مجموع صفحه‌های واحدها باید **دقیقاً** برابر عددی باشد که
`load_profile.py` برای همان (مرحله، درس) حساب می‌کند. اگر نباشد،
`build_program.py` می‌شکند — تا هیچ صفحه‌ای بی‌صدا گم نشود.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "data" / "curriculum-reference.json"
MATRIX = ROOT / "data" / "curriculum-matrix.json"

SUBJECT_KEY = {"زیست‌شناسی": "bio", "ریاضی": "math", "فیزیک": "phys", "شیمی": "chem"}

# همان جدول‌های scripts/load_profile.py — یک منبع حقیقت، دو مصرف‌کننده.
PHYS_SUBRANGE = {
    (2, 12, 1): (1, 13),
    (3, 10, 4): (83, 95),
    (3, 12, 1): (13, 26),
    (4, 12, 2): (27, 32),
    (5, 12, 2): (33, 52),
    (7, 11, 2): (39, 55),
    (7, 12, 3): (53, 64),
    (8, 11, 2): (56, 64),
    (8, 12, 3): (65, 78),
    (9, 11, 3): (65, 90),
    (9, 12, 3): (79, 94),
    (10, 11, 3): (91, 104),
    (10, 12, 4): (95, 110),
    (11, 12, 4): (111, 125),
}
CHEM_SUBRANGE = {
    (6, 12, 1): (1, 18),
    (7, 12, 1): (13, 36),
}
MATH_EXTRA = {(10, 12, 6): (121, 148)}

MATH_SPANS = {
    (12, 1): (1, 29), (12, 2): (31, 48), (12, 3): (49, 76), (12, 4): (77, 100),
    (12, 5): (101, 120), (12, 6): (121, 142), (12, 7): (143, 148),
    (10, 1): (1, 27), (10, 2): (28, 46), (10, 3): (47, 68), (10, 4): (69, 82),
    (10, 5): (94, 117), (10, 6): (118, 140), (10, 7): (141, 151),
    (11, 1): (1, 10), (11, 2): (19, 24), (11, 3): (25, 30), (11, 4): (31, 46),
    (11, 5): (47, 70), (11, 6): (71, 94), (11, 7): (95, 118),
}

# عنوان‌هایی که خودِ پوستر در ستون فیزیک/شیمی نوشته است (نقل مستقیم).
# کلید: (پایه، فصل) → فهرست (برچسب، اول، آخر) به ترتیب صفحه.
POSTER_TOPICS: dict[tuple[str, int, int], list[tuple[str, int, int]]] = {
    ("phys", 12, 1): [
        ("حرکت با سرعت ثابت", 1, 13),
        ("شتاب ثابت و حرکت با شتاب یکنواخت", 14, 26),
    ],
    ("phys", 10, 4): [
        ("دما و گرما تا تغییر حالت‌های ماده", 83, 95),
        ("تغییر حالت‌های ماده تا پایان فصل", 96, 120),
    ],
    ("phys", 12, 2): [
        ("دینامیک تا نیروی اصطکاک", 27, 32),
        ("نیروی اصطکاک و تکانه تا قانون دوم نیوتون", 33, 52),
    ],
    ("phys", 11, 2): [
        ("جریان و مدار تا توان در مدارهای الکتریکی", 39, 55),
        ("توان در مدارهای الکتریکی تا پایان فصل", 56, 64),
    ],
    ("phys", 12, 3): [
        ("نوسان تا موج و انواع آن", 53, 64),
        ("موج و انواع آن تا بازتاب موج", 65, 78),
        ("مشخصه‌های موج تا پایان فصل", 79, 94),
    ],
    ("phys", 11, 3): [
        ("مغناطیس تا ویژگی‌های مغناطیسی مواد", 65, 90),
        ("القای الکترومغناطیسی تا پایان فصل", 91, 104),
    ],
    ("phys", 12, 4): [
        ("فیزیک هسته‌ای تا ساختار هسته", 95, 110),
        ("ساختار هسته تا پایان فصل", 111, 125),
    ],
    ("chem", 12, 1): [
        ("مولکول‌ها در خدمت تندرستی تا اسید و باز", 1, 18),
        ("اسید و باز تا پایان فصل", 19, 36),
    ],
}


@dataclass(frozen=True)
class Unit:
    subject: str
    grade: int
    chapter: int
    label: str
    start: int
    end: int
    kind: str  # gofar | segment | chapter | subrange

    @property
    def pages(self) -> int:
        return self.end - self.start + 1


def _fill_gaps(units: list[Unit], lo: int, hi: int) -> list[Unit]:
    """بستن شکاف بین واحدها تا پوشش [lo, hi] کامل شود — بسته به واحد مجاور.

    شکاف واقعی وجود دارد: صفحهٔ آغازین هر فصل زیست به هیچ گفتاری تعلق ندارد
    (مثلاً فصل ۱ دهم گفتارها از ص ۲ شروع می‌شوند ولی فصل از ص ۱). اگر این
    صفحه‌ها به واحدی نسبت داده نشوند، جمع واحدها کمتر از جمع فصل‌ها می‌شود و
    همان صفحه‌ها بی‌صدا از برنامه حذف می‌شوند. اینجا صریح به واحد مجاور
    چسبانده می‌شوند و «صفحهٔ آغازین فصل» هم در عنوان می‌آید.
    """
    if not units:
        return units
    out = list(units)
    if out[0].start > lo:
        first = out[0]
        out[0] = Unit(first.subject, first.grade, first.chapter,
                      first.label + " (با صفحهٔ آغازین فصل)", lo, first.end, first.kind)
    for i in range(len(out) - 1):
        a, b = out[i], out[i + 1]
        if b.start > a.end + 1:
            out[i] = Unit(a.subject, a.grade, a.chapter, a.label, a.start, b.start - 1, a.kind)
    if out[-1].end < hi:
        last = out[-1]
        out[-1] = Unit(last.subject, last.grade, last.chapter, last.label, last.start, hi, last.kind)
    return out


def _load() -> tuple[dict, dict]:
    return (
        json.loads(REF.read_text(encoding="utf-8")),
        json.loads(MATRIX.read_text(encoding="utf-8")),
    )


def _bio_units(ref: dict, grade: int, chapter: int, lo: int, hi: int) -> list[Unit]:
    book = ref["bio"][str(grade)]
    ch = next(c for c in book["chapters"] if c["no"] == chapter)
    out: list[Unit] = []
    for g in ch["goftars"]:
        a, b = max(g["start"], lo), min(g["end"], hi)
        if a > b:
            continue
        label = f"فصل {fa_num(chapter)}، گفتار {fa_num(g['no'])}: {g['title']}"
        out.append(Unit("bio", grade, chapter, label, a, b, "gofar"))
    if not out:  # بازهٔ جزئی که با هیچ گفتاری هم‌پوشانی ندارد
        out.append(Unit("bio", grade, chapter, f"فصل {fa_num(chapter)}: {ch['title']}", lo, hi, "chapter"))
    return out


def _math_units(ref: dict, grade: int, chapter: int, lo: int, hi: int) -> list[Unit]:
    segs = ref["math"]["segments_by_grade"][str(grade)]
    out: list[Unit] = []
    for s in segs:
        a, b = max(s["range"][0], lo), min(s["range"][1], hi)
        if a > b:
            continue
        out.append(Unit("math", grade, chapter, s["topic"], a, b, "segment"))
    if not out:
        out.append(Unit("math", grade, chapter,
                        f"فصل {fa_num(chapter)} (بازهٔ {fa_num(lo)}–{fa_num(hi)})", lo, hi, "chapter"))
    return out


def _sci_units(ref: dict, subj: str, grade: int, chapter: int, lo: int, hi: int) -> list[Unit]:
    book = ref["physics" if subj == "phys" else "chemistry"][str(grade)]
    ch = next(c for c in book["chapters"] if c["no"] == chapter)
    out: list[Unit] = []
    for label, a, b in POSTER_TOPICS.get((subj, grade, chapter), []):
        a2, b2 = max(a, lo), min(b, hi)
        if a2 > b2:
            continue
        out.append(Unit(subj, grade, chapter, label, a2, b2, "subrange"))
    if not out:
        out.append(Unit(subj, grade, chapter, ch["title"], lo, hi, "chapter"))
    return out


def stage_units(stage: int, column: str) -> list[Unit]:
    """واحدهای یک (مرحله، ستون)، مرتب بر اساس پایه و سپس صفحه.

    `column` یکی از «زیست‌شناسی/ریاضی/فیزیک/شیمی» است (کلید ماتریس).
    """
    ref, matrix = _load()
    subj = SUBJECT_KEY[column]
    row = next(r for r in matrix["rows"] if r["stage"] == stage)
    cbg = row[column].get("chapters_by_grade") or {}
    units: list[Unit] = []
    for grade_s in sorted(cbg, key=int):
        grade = int(grade_s)
        for chapter in cbg[grade_s]:
            if subj == "bio":
                book = ref["bio"][str(grade)]
                ch = next(c for c in book["chapters"] if c["no"] == chapter)
                lo, hi = ch["start"], ch["end"]
            elif subj == "math":
                lo, hi = MATH_SPANS[(grade, chapter)]
                lo, hi = MATH_EXTRA.get((stage, grade, chapter), (lo, hi))
            else:
                book = ref["physics" if subj == "phys" else "chemistry"][str(grade)]
                ch = next(c for c in book["chapters"] if c["no"] == chapter)
                lo, hi = ch["start"], ch["end"]
                table = PHYS_SUBRANGE if subj == "phys" else CHEM_SUBRANGE
                lo, hi = table.get((stage, grade, chapter), (lo, hi))

            if subj == "bio":
                units.extend(_fill_gaps(_bio_units(ref, grade, chapter, lo, hi), lo, hi))
            elif subj == "math":
                units.extend(_fill_gaps(_math_units(ref, grade, chapter, lo, hi), lo, hi))
            else:
                units.extend(_fill_gaps(_sci_units(ref, subj, grade, chapter, lo, hi), lo, hi))
    return units


GRADE_FA = {10: "دهم", 11: "یازدهم", 12: "دوازدهم"}

_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def fa_num(n: int) -> str:
    """هر عددی که به متن فارسی می‌رود، رقم فارسی می‌شود.

    دلیل: در نسخهٔ اول عنوان‌ها «فصل 1، گفتار 1 … ص 1–6» با رقم لاتین چاپ
    شدند — خواندنش برای دانش‌آموز فارسی‌زبان آزاردهنده است و با بقیهٔ
    برنامه (که تاریخ‌هایش فارسی است) ناهمگون.
    """
    return str(n).translate(_DIGITS)


def unit_title(u: Unit, column: str, brief: bool = False) -> str:
    """عنوان باکس — همیشه نام مبحث + بازهٔ صفحه (قانون ۲ قرارداد)."""
    if brief:
        return f"{u.label} — ص {fa_num(u.start)}–{fa_num(u.end)}"
    return f"{column} {GRADE_FA[u.grade]} | {u.label} — ص {fa_num(u.start)}–{fa_num(u.end)}"


if __name__ == "__main__":
    import sys

    for stage in range(1, 12):
        total = {}
        for col in SUBJECT_KEY:
            us = stage_units(stage, col)
            total[SUBJECT_KEY[col]] = sum(u.pages for u in us)
        print(f"R{stage:<3}", total)
