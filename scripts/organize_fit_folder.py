#!/usr/bin/env python3
"""Organize Fit_XX: keep *.fpj and *.pdf at root; move rest to other/."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

KEEP_ROOT_SUFFIXES = {".fpj", ".pdf"}


def organize(fit_dir: Path) -> None:
    fit_dir = fit_dir.resolve()
    other = fit_dir / "other"
    other.mkdir(exist_ok=True)

    for item in list(fit_dir.iterdir()):
        if item.name == "other":
            continue
        if item.is_file() and item.suffix.lower() in KEEP_ROOT_SUFFIXES:
            continue
        if item.is_file():
            dest = other / item.name
            if dest.exists():
                dest.unlink()
            shutil.move(str(item), str(dest))


def main() -> int:
    fit_dir = Path(sys.argv[1])
    organize(fit_dir)
    print(str(fit_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())