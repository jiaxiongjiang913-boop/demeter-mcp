#!/usr/bin/env python3
"""Apply publish-time anonymization. Local files keep real paths; run only before git push."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Longest / most specific patterns first (plain text, not regex).
TEXT_REPLACEMENTS: list[tuple[str, str]] = [
    ("E:/XAFS/Hard-Line 17B/A-MoOx/260330/Mo", "<YOUR_XAFS_PROJECT_DIR>"),
    ("D:/texlive/2026/bin/windows", "<TEXLIVE_BIN_DIR>"),
    ("D:\\anaconda3\\python.exe", "<YOUR_PYTHON_EXE>"),
    ("D:\\DemeterPerl", "<DEMETER_INSTALL_DIR>"),
    ("C:\\path\\to\\demeter-mcp", "<PATH_TO_DEMETER_MCP>"),
    ("E:\\XAFS\\...\\Mo", "<YOUR_XAFS_PROJECT_DIR>"),
    ("(e.g. `D:\\DemeterPerl`)", "(install locally; set `DEMETER_BASE`)"),
]

TRACKED_GLOBS = [
    "README.md",
    "config.example.toml",
    "demeter_env.py",
    "server.py",
    "scripts/generate_enot10_fit_data.pl",
    "scripts/render_enot10_latex.py",
]

DEMETER_ENV_PUBLIC = '''"""Demeter/IFEFFIT environment helpers for the MCP bridge."""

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
    system_root = os.environ.get("SystemRoot", r"C:\\Windows")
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
'''

SERVER_IMPORT_PATCH = (
    "from demeter_env import (\n"
    "    ARTEMIS_BAT,\n"
    "    DEMETER_BASE,\n"
    "    WORK_DIR,\n"
    "    open_artemis,\n"
    "    run_perl,\n"
    "    run_python,\n"
    ")\n"
)

SERVER_IMPORT_PUBLIC = (
    "from demeter_env import (\n"
    "    WORK_DIR,\n"
    "    artemis_bat,\n"
    "    demeter_base,\n"
    "    open_artemis,\n"
    "    run_perl,\n"
    "    run_python,\n"
    ")\n"
)

SERVER_CHECK_PATCH = (
    '    result["demeter_base"] = str(DEMETER_BASE)\n'
    '    result["artemis"] = str(ARTEMIS_BAT)\n'
)

SERVER_CHECK_PUBLIC = (
    "    try:\n"
    '        result["demeter_base"] = str(demeter_base())\n'
    '        result["artemis"] = str(artemis_bat())\n'
    "    except RuntimeError as exc:\n"
    '        result["config_error"] = str(exc)\n'
)

RENDER_XELATEX_PATCH = 'XELATEX = Path(r"D:/texlive/2026/bin/windows/xelatex.exe")'

RENDER_XELATEX_PUBLIC = '''import os
import shutil

def resolve_xelatex() -> Path:
    raw = os.environ.get("TEXLIVE_BIN")
    if raw:
        candidate = Path(raw) / "xelatex.exe"
        if candidate.exists():
            return candidate
        raise FileNotFoundError(
            f"xelatex not found under TEXLIVE_BIN={raw}. "
            "Set TEXLIVE_BIN to your TeX Live bin directory."
        )
    found = shutil.which("xelatex")
    if found:
        return Path(found)
    raise FileNotFoundError(
        "xelatex not found. Set TEXLIVE_BIN (e.g. C:/texlive/2026/bin/windows) "
        "or add xelatex to PATH."
    )
'''

PL_DEFAULT_BLOCK = """        my $base = 'E:/XAFS/Hard-Line 17B/A-MoOx/260330/Mo';
        $cfg = {
            project_base => $base,
            prj_file     => File::Spec->catfile($base, 'data', 'MoOx.prj'),
            feff_inp     => File::Spec->catfile($base, 'results', 'Feff_aMoO3', 'feff.inp'),
            fit_root     => File::Spec->catfile($base, 'Fit'),
            record_index => 1,
            enot_min     => -10,
            enot_max     => 10,
        };"""

PL_DEFAULT_PUBLIC = """        die "Usage: $0 <config.json|project_base>\\n"
          . "  Provide a JSON config or project_base path; set paths in your own config file.\\n";"""


def apply_text_rules(content: str) -> str:
    for old, new in TEXT_REPLACEMENTS:
        content = content.replace(old, new)
    return content


def sanitize_file(rel: str) -> None:
    path = ROOT / rel
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8", errors="replace")

    if rel == "demeter_env.py":
        path.write_text(DEMETER_ENV_PUBLIC, encoding="utf-8", newline="\n")
        return
    if rel == "server.py":
        text = text.replace(SERVER_IMPORT_PATCH, SERVER_IMPORT_PUBLIC)
        text = text.replace(
            "    ARTEMIS_BAT,\n    DEMETER_BASE,\n",
            "",
        )
        if SERVER_CHECK_PATCH in text:
            text = text.replace(SERVER_CHECK_PATCH, SERVER_CHECK_PUBLIC)
        path.write_text(apply_text_rules(text), encoding="utf-8", newline="\n")
        return
    if rel == "scripts/render_enot10_latex.py":
        if RENDER_XELATEX_PATCH in text:
            text = text.replace(
                "from pathlib import Path\n\n" + RENDER_XELATEX_PATCH,
                "from pathlib import Path\n\n" + RENDER_XELATEX_PUBLIC,
            )
            text = text.replace("str(XELATEX)", "str(resolve_xelatex())")
            text = text.replace(
                "    for _ in range(2):\n        subprocess.run(\n            [\n                str(XELATEX),",
                "    xelatex = resolve_xelatex()\n    for _ in range(2):\n        subprocess.run(\n            [\n                str(xelatex),",
            )
        path.write_text(apply_text_rules(text), encoding="utf-8", newline="\n")
        return
    if rel == "scripts/generate_enot10_fit_data.pl":
        if PL_DEFAULT_BLOCK in text:
            text = text.replace(PL_DEFAULT_BLOCK, PL_DEFAULT_PUBLIC)
        path.write_text(apply_text_rules(text), encoding="utf-8", newline="\n")
        return

    path.write_text(apply_text_rules(text), encoding="utf-8", newline="\n")


def main() -> int:
    for rel in TRACKED_GLOBS:
        sanitize_file(rel)
    print("Sanitized for GitHub:", ", ".join(TRACKED_GLOBS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())