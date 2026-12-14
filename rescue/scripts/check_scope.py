#!/usr/bin/env python3
"""نگهبان دامنه — «هیچ فایلی بیرون از rescue/ تغییر نمی‌کند».

این همان درخواست اصلی کاربر است: «فقط داخل آن فولدر تغییرات را ذخیره کنی».
این اسکریپت آن را از یک قرار شفاهی به یک کنترل اجرایی تبدیل می‌کند.

اجرا:  python3 rescue/scripts/check_scope.py
کد خروجی ۰ = دامنه پاک است.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALLOWED_PREFIX = "rescue/"
# تنها فایل بیرونی که مجاز است ایجاد شود (تنها برای همین ریپوی خالی لازم است)
ALLOWED_EXACT = {".gitignore"}


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=str(ROOT), capture_output=True, text=True, check=False
    ).stdout


def main() -> int:
    print("== ۱) تغییرات کارگاهی (working tree) ==")
    out = git("status", "--porcelain")
    if not out.strip():
        print("✅ هیچ تغییری وجود ندارد")
        return 0

    offenders, ok_files = [], []
    for line in out.splitlines():
        status, _, path = line[:2], line[2], line[3:].strip()
        if " -> " in path:  # rename
            path = path.split(" -> ")[-1]
        path = path.strip('"')
        if path.startswith(ALLOWED_PREFIX) or path in ALLOWED_EXACT:
            ok_files.append(path)
        else:
            offenders.append((status.strip(), path))

    for p in ok_files:
        print(f"✅ {p}")
    for st, p in offenders:
        print(f"❌ بیرون از دامنه: [{st}] {p}")

    print("\n== ۲) commitهای این شاخه ==")
    # core.quotePath مسیرهای فارسی را «"rescue/\330\250…"» نقل‌قول می‌کند؛
    # بدون برداشتن گیومه، همهٔ فایل‌ها بیرون از دامنه دیده می‌شوند.
    log = git("-c", "core.quotePath=false", "log", "--name-only",
              "--pretty=format:__C__", "origin/main..HEAD")
    committed = []
    for l in log.splitlines():
        l = l.strip().strip('"')
        if l and l != "__C__":
            committed.append(l)
    bad = [p for p in committed if not p.startswith(ALLOWED_PREFIX) and p not in ALLOWED_EXACT]
    if committed:
        print(f"{len(committed)} فایل در commitها؛ {len(bad)} فایل بیرون از دامنه")
        for p in bad:
            print(f"❌ commit شده بیرون از دامنه: {p}")
    else:
        print("هنوز commitی زده نشده")

    total_bad = len(offenders) + len(bad)
    print()
    print("PASS" if total_bad == 0 else f"FAIL — {total_bad} مورد بیرون از rescue/")
    return 0 if total_bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
