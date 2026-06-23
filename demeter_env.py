"""Demeter/IFEFFIT environment helpers for the MCP bridge."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

def demeter_base() -> Path:
    raw = os.environ.get("DEMETER_BASE")
    if not raw:
        raise RuntimeError(
            "DEMETER_BASE is not set. Point it to your Demeter/Artemis install "
            "directory (see README.md and config.example.toml)."
        )
    return Path(raw)


def perl_exe() -> Path:
    base = demeter_base()
    return Path(os.environ.get("DEMETER_PERL", base / "perl" / "bin" / "perl.exe"))


def artemis_bat() -> Path:
    base = demeter_base()
    return Path(
        os.environ.get(
            "DEMETER_ARTEMIS",
            base / "perl" / "site" / "bin" / "dartemis.bat",
        )
    )


SCRIPTS_DIR = Path(__file__).resolve().parent / "scripts"
WORK_DIR = Path(os.environ.get("DEMETER_MCP_WORK", Path.home() / ".grok" / "demeter-mcp-work"))


def _resolve_python() -> Path:
    for candidate in (
        os.environ.get("DEMETER_PYTHON"),
        os.environ.get("PYTHON"),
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
    base_path = demeter_base()
    base = str(base_path)
    env = os.environ.copy()
    env["DEMETER_BASE"] = base
    env["IFEFFIT_DIR"] = str(base_path / "c" / "share" / "ifeffit")
    env["DOTDIR"] = str(Path(os.environ.get("APPDATA", "")) / "demeter")
    prepend = os.pathsep.join(
        [
            str(base_path / "c" / "bin"),
            str(base_path / "perl" / "site" / "bin"),
            str(base_path / "perl" / "bin"),
            str(base_path / "c" / "bin" / "gnuplot" / "bin"),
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
    perl = perl_exe()
    if not perl.exists():
        return {"ok": False, "error": f"Perl not found: {perl}"}

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [str(perl), str(script), *args],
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
    launcher = artemis_bat()
    if not launcher.exists():
        return {"ok": False, "error": f"Artemis launcher not found: {launcher}"}

    cmd = [str(launcher)]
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
        "artemis": str(launcher),
        "project": project_path,
        "message": "Artemis GUI launched",
    }