"""بسط تقویم چتر نجات به برگ‌های هفتگی.

قانون‌ها (docs/02 §۲ و docs/03 B7):
  * تاریخ آزمون‌ها فقط از data/stages.json خوانده می‌شود (هیچ +14).
  * هر آزمون **جمعه** است؛ شش روز قبلش شنبه…پنجشنبه = یک برگ.
  * برگ‌های بین دو آزمون = شمارش کامل هفته‌ها؛ برگ آخرِ هر بازه، برگِ منتهی به آزمون است.
  * بازهٔ بدون آزمون بعدی (پس از ۴ تیر) برگ ندارد.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGES = ROOT / "data" / "stages.json"
DAY_NAMES = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]


@dataclass
class Sheet:
    index: int
    stage_no: int
    week_in_stage: int
    weeks_in_stage: int
    start_jalali: str
    end_jalali: str  # پنجشنبه
    exam_jalali: str  # جمعهٔ پایان دوره
    days: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def build_sheets(stages_path: Path = STAGES) -> list[Sheet]:
    import jdatetime

    data = json.loads(stages_path.read_text(encoding="utf-8"))

    exams: list[tuple[int, jdatetime.date]] = []
    for s in data["stages"]:
        if not s.get("date_jalali"):
            raise ValueError(f"مرحلهٔ {s['no']} تاریخ ندارد — تقویم ناقص است، بساز و حدس نزن")
        y, m, d = (int(x) for x in s["date_jalali"].split("-"))
        exams.append((s["no"], jdatetime.date(y, m, d)))
    for c in data["comprehensive"]:
        if c.get("date_jalali"):
            y, m, d = (int(x) for x in c["date_jalali"].split("-"))
            exams.append((c.get("no") or 0, jdatetime.date(y, m, d)))
    exams.sort(key=lambda t: t[1])

    sheets: list[Sheet] = []
    for (no, exam), (_, nxt) in zip(exams, exams[1:]):
        gap = (nxt.togregorian() - exam.togregorian()).days
        if gap % 7:
            raise ValueError(f"فاصلهٔ {exam} تا {nxt} مضرب ۷ نیست ({gap} روز)")
        weeks = gap // 7
        for w in range(weeks):
            end = exam + jdatetime.timedelta(days=7 * (w + 1) - 1)  # پنجشنبه
            start = exam + jdatetime.timedelta(days=7 * w + 1)  # شنبه
            sheets.append(
                Sheet(
                    index=len(sheets) + 1,
                    stage_no=no,
                    week_in_stage=w + 1,
                    weeks_in_stage=weeks,
                    start_jalali=start.isoformat(),
                    end_jalali=end.isoformat(),
                    exam_jalali=nxt.isoformat(),
                    days=[DAY_NAMES[(start.weekday() + i) % 7] for i in range(6)],
                )
            )
    return sheets


def main() -> int:
    import jdatetime

    sheets = build_sheets()
    print(f"{len(sheets)} برگ هفتگی")
    print(f"{'#':>3} {'مرحله':>6} {'هفته':>5} {'شنبه':>12} {'پنجشنبه':>12} {'آزمون':>12}  درست؟")
    bad = 0
    for s in sheets:
        start = jdatetime.date.fromisoformat(s.start_jalali)
        end = jdatetime.date.fromisoformat(s.end_jalali)
        exam = jdatetime.date.fromisoformat(s.exam_jalali)
        ok = (
            start.strftime("%A") == "Saturday"
            and end.strftime("%A") == "Thursday"
            and exam.strftime("%A") == "Friday"
            and (end.togregorian() - start.togregorian()).days == 5
        )
        bad += 0 if ok else 1
        print(f"{s.index:>3} {s.stage_no:>6} {s.week_in_stage}/{s.weeks_in_stage:<3} "
              f"{s.start_jalali:>12} {s.end_jalali:>12} {s.exam_jalali:>12}  {'✅' if ok else '❌'}")
    print()
    print("PASS" if not bad else f"FAIL — {bad} برگ ناسازگار")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
