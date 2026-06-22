"""Demeter/IFEFFIT environment helpers for the MCP bridge."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

DEMETER_BASE = Path(os.environ.get("DEMETER_BASE", r"D:\DemeterPerl"))
PERL_EXE = Path(os.environ.get("DEMETER_PERL", DEMETER_BASE / "perl" / "bin" / "perl.exe"))
ARTEMIS_BAT = Path(
    os.environ.get(
        "DEMETER_ARTEMIS",
        DEMETER_BASE / "perl" / "site" / "bin" / "dartemis.bat",
    )
)
SCRIPTS_DIR = Path(__file__).resolve().parent / "scripts"
WORK_DIR = Path(os.environ.get("DEMETER_MCP_WORK", Path.home() / ".grok" / "demeter-mcp-work"))
def _resolve_python() -> Path:
    for candidate in (
        os.environ.get("DEMETER_PYTHON"),
        os.environ.get("PYTHON"),
        r"D:\anaconda3\python.exe",
        "python",
    ):
        if not candidate:
            continue
        p = Path(candidate)
        if p.exists() or candidate == "python":
            return p
    return Path("python")


PYTHON_EXE = _resolve_python()


def demeter_env() -> dict[str, str]:
    base = str(DEMETER_BASE)
    env = os.environ.copy()
    env["DEMETER_BASE"] = base
    env["IFEFFIT_DIR"] = str(DEMETER_BASE / "c" / "share" / "ifeffit")
    env["DOTDIR"] = str(Path(os.environ.get("APPDATA", "")) / "demeter")
    prepend = os.pathsep.join(
        [
            str(DEMETER_BASE / "c" / "bin"),
            str(DEMETER_BASE / "perl" / "site" / "bin"),
            str(DEMETER_BASE / "perl" / "bin"),
            str(DEMETER_BASE / "c" / "bin" / "gnuplot" / "bin"),
        ]
    )
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    system32 = str(Path(system_root) / "System32")
    env["COMSPEC"] = os.environ.get("COMSPEC", str(Path(system32) / "cmd.exe"))
    env["PATH"] = prepend + os.pathsep + system32 + os.pathsep + env.get("PATH", "")
    return env


def run_perl(script_name: str, *args: str, timeout: int = 600) -> dict[str, Any]:
    script = SCRIPTS_DIR / script_name
    if not script.exists():
        return {"ok": False, "error": f"Script not found: {script}"}
    if not PERL_EXE.exists():
        return {"ok": False, "error": f"Perl not found: {PERL_EXE}"}

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [str(PERL_EXE), str(script), *args],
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

    if stdout:
        for candidate in reversed(stdout.splitlines()):
            line = candidate.strip()
            if not line.startswith("{"):
                continue
            try:
                result = json.loads(line)
                result.setdefault("exit_code", proc.returncode)
                if stderr and "stderr" not in result:
                    result["stderr"] = stderr
                return result
            except json.JSONDecodeError:
                continue
        # Fallback: find embedded JSON object in mixed stdout (Demeter banner noise)
        start = stdout.rfind("{")
        end = stdout.rfind("}")
        if start != -1 and end > start:
            try:
                result = json.loads(stdout[start : end + 1])
                result.setdefault("exit_code", proc.returncode)
                if stderr and "stderr" not in result:
                    result["stderr"] = stderr
                return result
            except json.JSONDecodeError:
                pass

    return {
        "ok": proc.returncode == 0,
        "exit_code": proc.returncode,
        "stdout": stdout,
        "stderr": stderr,
        "error": stderr or stdout or f"perl exited with code {proc.returncode}",
    }


def run_python(script_name: str, *args: str, timeout: int = 900) -> dict[str, Any]:
    script = SCRIPTS_DIR / script_name
    if not script.exists():
        return {"ok": False, "error": f"Script not found: {script}"}

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [str(PYTHON_EXE), str(script), *args],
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

    if stdout:
        for candidate in reversed(stdout.splitlines()):
            line = candidate.strip()
            if not line.startswith("{"):
                continue
            try:
                result = json.loads(line)
                result.setdefault("exit_code", proc.returncode)
                if stderr and "stderr" not in result:
                    result["stderr"] = stderr
                return result
            except json.JSONDecodeError:
                continue
        start = stdout.rfind("{")
        end = stdout.rfind("}")
        if start != -1 and end > start:
            try:
                result = json.loads(stdout[start : end + 1])
                result.setdefault("exit_code", proc.returncode)
                if stderr and "stderr" not in result:
                    result["stderr"] = stderr
                return result
            except json.JSONDecodeError:
                pass

    return {
        "ok": proc.returncode == 0,
        "exit_code": proc.returncode,
        "stdout": stdout,
        "stderr": stderr,
        "error": stderr or stdout or f"python exited with code {proc.returncode}",
    }


def open_artemis(project_path: str | None = None) -> dict[str, Any]:
    if not ARTEMIS_BAT.exists():
        return {"ok": False, "error": f"Artemis launcher not found: {ARTEMIS_BAT}"}

    cmd = [str(ARTEMIS_BAT)]
    if project_path:
        p = Path(project_path)
        if not p.exists():
            return {"ok": False, "error": f"Project file not found: {project_path}"}
        cmd.append(str(p.resolve()))

    proc = subprocess.Popen(
        cmd,
        env=demeter_env(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.DETACHED_PROCESS if os.name == "nt" else 0,
    )
    return {
        "ok": True,
        "pid": proc.pid,
        "artemis": str(ARTEMIS_BAT),
        "project": project_path,
        "message": "Artemis GUI launched",
    }