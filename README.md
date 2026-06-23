# demeter-mcp

MCP bridge for **Demeter / Artemis / IFEFFIT** EXAFS fitting. Lets Grok (or any MCP client) run headless fits, build Artemis projects, generate LaTeX reports, and launch the Artemis GUI.

## Requirements

- Windows (tested)
- [Demeter](https://bruceravel.github.io/demeter/) / Artemis installed locally
- Python 3.10+ with `mcp` package
- XeLaTeX (optional, for PDF reports via `demeter_fit_and_report`)

## Environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `DEMETER_BASE` | **Yes** | Demeter/Artemis install root |
| `DEMETER_PYTHON` | Recommended | Python executable used to run helper scripts |
| `DEMETER_PERL` | No | Override Perl path (default: `<DEMETER_BASE>/perl/bin/perl.exe`) |
| `DEMETER_ARTEMIS` | No | Override Artemis launcher (default under `<DEMETER_BASE>`) |
| `TEXLIVE_BIN` | For PDF | TeX Live `bin/...` directory containing `xelatex.exe` |
| `DEMETER_MCP_WORK` | No | Working directory (default: `~/.grok/demeter-mcp-work`) |

## Grok configuration

Copy `config.example.toml` and replace all `<...>` placeholders with your paths. Then merge into `~/.grok/config.toml`:

```toml
[mcp_servers.demeter]
command = "<YOUR_PYTHON_EXE>"
args = ["<PATH_TO_DEMETER_MCP>/server.py"]
env = { DEMETER_BASE = "<DEMETER_INSTALL_DIR>", DEMETER_PYTHON = "<YOUR_PYTHON_EXE>" }
enabled = true
startup_timeout_sec = 30
tool_timeout_sec = 900
```

Restart Grok and verify with `/mcps`.

## MCP tools (6)

| Tool | Description |
|------|-------------|
| `demeter_check` | Verify Demeter/Perl/IFEFFIT |
| `demeter_list_prj_records` | List Athena `.prj` records |
| `demeter_run_fit` | Generic headless EXAFS fit |
| `demeter_build_artemis_project` | Build `.fpj` (2-shell a-MoO₃ model) |
| `demeter_fit_and_report` | **One-click** `Fit_XX` batch (fpj + PDF + `other/`) |
| `demeter_open_artemis` | Launch Artemis GUI |

## One-click fit batch

`demeter_fit_and_report` with `project_base` pointing to your XAFS project root:

```
project_base = <YOUR_XAFS_PROJECT_DIR>
```

Defaults: `data/MoOx.prj`, `results/Feff_aMoO3/feff.inp`, ΔE₀ restrained to ±10 eV.

Output layout:

```
Fit_XX/
├── *.fpj
├── *_report.pdf
└── other/          # tex, json, logs
```

## CLI (without MCP)

```powershell
python scripts/fit_and_report.py <config.json>
```

Pass a JSON config or project base path — there is no bundled default project directory.

## License

MIT