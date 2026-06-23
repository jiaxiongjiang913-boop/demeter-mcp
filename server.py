#!/usr/bin/env python3
"""MCP bridge for Demeter/Artemis EXAFS fitting."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from demeter_env import (
    WORK_DIR,
    artemis_bat,
    demeter_base,
    open_artemis,
    run_perl,
    run_python,
)

mcp = FastMCP("demeter_mcp")


def _json(data: dict[str, Any]) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False)


@mcp.tool()
def demeter_check() -> str:
    """Verify Demeter/IFEFFIT installation and Perl module load."""
    result = run_perl("check_env.pl", timeout=30)
    try:
        result["demeter_base"] = str(demeter_base())
        result["artemis"] = str(artemis_bat())
    except RuntimeError as exc:
        result["config_error"] = str(exc)
    return _json(result)


@mcp.tool()
def demeter_list_prj_records(prj_file: str) -> str:
    """List Athena project (.prj) records with index, label, and datatype."""
    path = Path(prj_file)
    if not path.exists():
        return _json({"ok": False, "error": f"File not found: {prj_file}"})
    return _json(run_perl("list_prj.pl", str(path.resolve()), timeout=60))


@mcp.tool()
def demeter_run_fit(
    prj_file: str,
    record_index: int,
    feff_inp: str,
    fft_kmin: float = 3.0,
    fft_kmax: float = 12.0,
    bft_rmin: float = 1.0,
    bft_rmax: float = 5.0,
    fit_kw: int = 2,
    path_indices: list[int] | None = None,
    output_fpj: str = "",
    fit_name: str = "mcp_fit",
) -> str:
    """Run headless EXAFS fit via Demeter/IFEFFIT (same engine as Artemis).

    Uses default GDS: amp, enot, alpha, sigma with isotropic expansion model.
    path_indices selects Feff scattering paths (0-based, default first path only).
    """
    for label, p in [("prj_file", prj_file), ("feff_inp", feff_inp)]:
        if not Path(p).exists():
            return _json({"ok": False, "error": f"{label} not found: {p}"})

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    cfg: dict[str, Any] = {
        "prj_file": str(Path(prj_file).resolve()),
        "record_index": record_index,
        "feff_inp": str(Path(feff_inp).resolve()),
        "fft_kmin": fft_kmin,
        "fft_kmax": fft_kmax,
        "bft_rmin": bft_rmin,
        "bft_rmax": bft_rmax,
        "fit_kw": fit_kw,
        "path_indices": path_indices if path_indices is not None else [0],
        "fit_name": fit_name,
    }
    if output_fpj:
        out = Path(output_fpj)
        out.parent.mkdir(parents=True, exist_ok=True)
        cfg["output_fpj"] = str(out.resolve())

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, dir=WORK_DIR, encoding="utf-8"
    ) as f:
        json.dump(cfg, f, indent=2)
        cfg_path = f.name

    try:
        result = run_perl("run_fit.pl", cfg_path, timeout=600)
        return _json(result)
    finally:
        Path(cfg_path).unlink(missing_ok=True)


@mcp.tool()
def demeter_build_artemis_project(
    prj_file: str,
    feff_inp: str,
    output_fpj: str,
) -> str:
    """Build an Artemis .fpj project: import Athena data, attach Feff paths, run fit, save."""
    for label, p in [("prj_file", prj_file), ("feff_inp", feff_inp)]:
        if not Path(p).exists():
            return _json({"ok": False, "error": f"{label} not found: {p}"})
    out = Path(output_fpj)
    out.parent.mkdir(parents=True, exist_ok=True)
    result = run_perl(
        "build_artemis_amoo3.pl",
        str(Path(prj_file).resolve()),
        str(Path(feff_inp).resolve()),
        str(out.resolve()),
        timeout=600,
    )
    return _json(result)


@mcp.tool()
def demeter_fit_and_report(
    project_base: str,
    prj_file: str = "",
    feff_inp: str = "",
    record_index: int = 1,
    enot_min: float = -10.0,
    enot_max: float = 10.0,
    open_artemis_gui: bool = False,
) -> str:
    """One-click a-MoO3 2-shell fit batch: creates Fit_XX with fpj+pdf at root, aux in other/.

    Runs constrained (+ unconstrained reference) Demeter fit, writes JSON/Demeter log,
    compiles LaTeX PDF report, and organizes the output folder.

    Defaults assume project_base contains data/MoOx.prj and results/Feff_aMoO3/feff.inp.
    """
    base = Path(project_base)
    if not base.is_dir():
        return _json({"ok": False, "error": f"project_base not found: {project_base}"})

    cfg: dict[str, Any] = {
        "project_base": str(base.resolve()),
        "record_index": record_index,
        "enot_min": enot_min,
        "enot_max": enot_max,
    }
    if prj_file:
        cfg["prj_file"] = str(Path(prj_file).resolve())
    if feff_inp:
        cfg["feff_inp"] = str(Path(feff_inp).resolve())
    cfg["fit_root"] = str((base / "Fit").resolve())

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, dir=WORK_DIR, encoding="utf-8"
    ) as f:
        json.dump(cfg, f, indent=2)
        cfg_path = f.name

    try:
        result = run_python("fit_and_report.py", cfg_path, timeout=900)
        if result.get("ok") and open_artemis_gui and result.get("fpj_primary"):
            art = open_artemis(result["fpj_primary"])
            result["artemis"] = art
        return _json(result)
    finally:
        Path(cfg_path).unlink(missing_ok=True)


@mcp.tool()
def demeter_open_artemis(project_fpj: str = "") -> str:
    """Launch Artemis GUI. Optionally open an .fpj project file."""
    return _json(open_artemis(project_fpj or None))


if __name__ == "__main__":
    mcp.run()