#!/usr/bin/env python3
"""One-shot: Demeter fit -> JSON -> LaTeX PDF -> Fit_XX folder layout."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from demeter_env import PYTHON_EXE, SCRIPTS_DIR, WORK_DIR, demeter_env, run_perl  # noqa: E402

SCRIPTS = SCRIPTS_DIR
PYTHON = PYTHON_EXE


def _run_python(script: str, *args: str, timeout: int = 900) -> dict[str, Any]:
    proc = subprocess.run(
        [str(PYTHON), str(SCRIPTS / script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=demeter_env(),
        timeout=timeout,
        cwd=str(WORK_DIR),
    )
    stdout = proc.stdout.strip()
    stderr = proc.stderr.strip()
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                data = json.loads(line)
                data.setdefault("exit_code", proc.returncode)
                if stderr and "stderr" not in data:
                    data["stderr"] = stderr
                return data
            except json.JSONDecodeError:
                continue
    return {
        "ok": proc.returncode == 0,
        "exit_code": proc.returncode,
        "stdout": stdout,
        "stderr": stderr,
        "error": stderr or stdout or f"python script failed: {script}",
    }


def fit_and_report(cfg: dict[str, Any]) -> dict[str, Any]:
    base = Path(cfg["project_base"]).resolve()
    prj = Path(cfg.get("prj_file") or base / "data" / "MoOx.prj").resolve()
    feff = Path(cfg.get("feff_inp") or base / "results" / "Feff_aMoO3" / "feff.inp").resolve()
    fit_root = Path(cfg.get("fit_root") or base / "Fit").resolve()

    for label, p in [("prj_file", prj), ("feff_inp", feff)]:
        if not p.exists():
            return {"ok": False, "error": f"{label} not found: {p}"}

    job = {
        "project_base": str(base),
        "prj_file": str(prj),
        "feff_inp": str(feff),
        "fit_root": str(fit_root),
        "record_index": int(cfg.get("record_index", 1)),
        "enot_min": float(cfg.get("enot_min", -10)),
        "enot_max": float(cfg.get("enot_max", 10)),
    }

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    cfg_path = WORK_DIR / "_fit_and_report_job.json"
    cfg_path.write_text(json.dumps(job, indent=2), encoding="utf-8")
    try:
        fit_result = run_perl("generate_enot10_fit_data.pl", str(cfg_path), timeout=900)
        if not fit_result.get("ok"):
            return {"ok": False, "stage": "fit", **fit_result}

        json_path = Path(fit_result["json"])
        render_result = _run_python("render_enot10_latex.py", str(json_path))
        if not render_result.get("ok"):
            return {"ok": False, "stage": "render", "fit": fit_result, **render_result}

        fit_dir = Path(fit_result["fit_dir"])
        pdf = fit_dir / "a-MoO3_2shell_enot10_report.pdf"
        fpj = fit_dir / "MoOx_2shell_enot10.fpj"

        return {
            "ok": True,
            "message": "Fit_XX batch complete (fpj + pdf at root, aux in other/)",
            "fit_dir": str(fit_dir),
            "fit_number": fit_dir.name,
            "fpj_primary": str(fpj) if fpj.exists() else None,
            "fpj_unconstrained": str(fit_dir / "MoOx_2shell_unconstrained.fpj"),
            "pdf": str(pdf) if pdf.exists() else render_result.get("pdf"),
            "json": str(json_path),
            "other_dir": str(fit_dir / "other"),
            "artemis_cmd": f'dartemis.bat "{fpj}"' if fpj.exists() else None,
            "fit": fit_result,
            "render": render_result,
        }
    finally:
        cfg_path.unlink(missing_ok=True)


def main() -> int:
    if len(sys.argv) < 2:
        print(json.dumps({"ok": False, "error": "usage: fit_and_report.py <config.json>"}))
        return 1
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    result = fit_and_report(cfg)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())