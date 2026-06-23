#!/usr/bin/env python3
"""Render LaTeX PDF report from a-MoO3 enot-constrained fit JSON."""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPORT_STEM = "a-MoO3_2shell_enot10_report"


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


def fmt_math(v, e=None, nd=3):
    if v is None:
        return "---"
    if e is not None and e > 0:
        return f"${v:.{nd}f} \\pm {e:.{nd}f}$"
    return f"${v:.{nd}f}$"


def organize(fit_dir: Path) -> None:
    other = fit_dir / "other"
    other.mkdir(exist_ok=True)
    for item in list(fit_dir.iterdir()):
        if item.name == "other":
            continue
        if item.is_file() and item.suffix.lower() in {".fpj", ".pdf"}:
            continue
        if item.is_file():
            dest = other / item.name
            if dest.exists():
                dest.unlink()
            shutil.move(str(item), str(dest))


def main() -> int:
    json_path = Path(sys.argv[1])
    data = json.loads(json_path.read_text(encoding="utf-8"))

    fit_dir = Path(data["fit_folder"])
    other_dir = fit_dir / "other"
    other_dir.mkdir(exist_ok=True)
    fit_num = data["fit_number"]
    stamp = data["timestamp"]
    con = data["constrained"]
    free = data["unconstrained"]
    g = con["gds"]

    cn_s, cn_l = g["cn_short"]["value"], g["cn_long"]["value"]
    cn_s_e, cn_l_e = g["cn_short"]["error"], g["cn_long"]["error"]
    cn_t_e = math.sqrt(cn_s_e**2 + cn_l_e**2)
    r_s = 1.730 + g["delr_s"]["value"]
    r_l = 2.250 + g["delr_l"]["value"]

    tex_path = other_dir / f"{REPORT_STEM}.tex"
    pdf_path = fit_dir / f"{REPORT_STEM}.pdf"
    tex = rf"""\documentclass[11pt,a4paper]{{article}}
\usepackage{{geometry}}
\geometry{{margin=2.2cm}}
\usepackage{{booktabs}}
\usepackage{{siunitx}}
\usepackage{{hyperref}}
\usepackage{{xeCJK}}
\setCJKmainfont{{Microsoft YaHei}}
\setCJKmonofont{{Microsoft YaHei}}
\title{{非晶 a-MoO$_3$ EXAFS 拟合报告\\（$\Delta E_0$ 约束于 $\pm 10$~eV）}}
\author{{Artemis / Demeter 自动报告}}
\date{{{stamp}}}

\begin{{document}}
\maketitle

\section{{实验与数据}}
\begin{{tabular}}{{@{{}}ll@{{}}}}
\toprule
样品 & a-MoO$_3$（非晶 MoO$_3$）\\
Athena 工程 & \texttt{{MoOx.prj}}（record 1: a-MoO$_3$.xdi）\\
吸收边 & Mo K 边（$E_0 \approx 20000$~eV）\\
数据列 & $\mu_{{\mathrm{{trans}}}}$\\
拟合编号 & Fit-{fit_num:02d}\\
\bottomrule
\end{{tabular}}

\section{{拟合模型}}
双壳层非晶 Mo--O 模型（\texttt{{Feff\_aMoO3}}），基于畸变 MoO$_6$ 八面体：
\begin{{itemize}}
  \item 短键壳层：Reff = 1.730~\AA，模型 degeneracy = 4
  \item 长键壳层：Reff = 2.250~\AA，模型 degeneracy = 2
  \item 振幅：$S_0^2 = 0.90$（def，固定）
  \item 路径振幅：短键 $S_0^2 \cdot \mathrm{{cn\_short}}/4$；长键 $S_0^2 \cdot \mathrm{{cn\_long}}/2$
\end{{itemize}}

\section{{拟合条件}}
\begin{{tabular}}{{@{{}}ll@{{}}}}
\toprule
$k$ 范围 & 2.5--13.0~\AA$^{{-1}}$\\
$R$ 范围 & 1.0--2.5~\AA\\
$k$ 权重 & 2\\
傅里叶窗 & Kaiser--Bessel，$\Delta k = 1.0$\\
拟合空间 & $R$ 空间\\
\bottomrule
\end{{tabular}}

\section{{能量位移约束}}
本次采用 Artemis restraint，将 $\Delta E_0$（\texttt{{enot}}）约束在 $\pm 10$~eV：
\begin{{verbatim}}
restrain res_enot = 1000*penalty(enot, -10, 10)
\end{{verbatim}}

\section{{拟合统计量}}
\begin{{tabular}}{{@{{}}lcc@{{}}}}
\toprule
统计量 & 约束 $\Delta E_0$ & 参考（无约束）\\
\midrule
Happiness (\%) & {con['happiness']:.2f} & {free['happiness']:.2f} \\
$R$-factor & {con['r_factor']:.5f} & {free['r_factor']:.5f} \\
$\chi^2$ & {con['chi_square']:.4f} & {free['chi_square']:.4f} \\
Reduced $\chi^2$ & {con['chi_reduced']:.4f} & {free['chi_reduced']:.4f} \\
独立点数 $N_{{\mathrm{{ind}}}}$ & {con['n_idp']:.2f} & {free['n_idp']:.2f} \\
可变参数数 & {con['n_varys']} & {free['n_varys']} \\
\bottomrule
\end{{tabular}}

\section{{GDS 拟合参数（约束后）}}
\begin{{tabular}}{{@{{}}llll@{{}}}}
\toprule
参数 & 类型 & 拟合值 & 说明\\
\midrule
amp & def & 0.900 & $S_0^2$\\
enot & guess & {fmt_math(g['enot']['value'], g['enot']['error'], 2)} eV & $\Delta E_0$\\
cn\_short & guess & {fmt_math(cn_s, cn_s_e, 2)} & 短键配位数\\
cn\_long  & guess & {fmt_math(cn_l, cn_l_e, 2)} & 长键配位数\\
delr\_s   & guess & {fmt_math(g['delr_s']['value'], g['delr_s']['error'], 3)}~\AA & 短键 $\Delta R$\\
delr\_l   & guess & {fmt_math(g['delr_l']['value'], g['delr_l']['error'], 3)}~\AA & 长键 $\Delta R$\\
sig2\_s   & guess & {fmt_math(g['sig2_s']['value'], g['sig2_s']['error'], 4)}~\AA$^2$ & 短键 $\sigma^2$\\
sig2\_l   & guess & {fmt_math(g['sig2_l']['value'], g['sig2_l']['error'], 4)}~\AA$^2$ & 长键 $\sigma^2$\\
res\_enot & restrain & {g['res_enot']['value']:.3f} & 约束惩罚项\\
\bottomrule
\end{{tabular}}

\section{{结构参数汇总}}
\begin{{tabular}}{{@{{}}lcccc@{{}}}}
\toprule
壳层 & CN & $R$ (\AA) & $\sigma^2$ (\AA$^2$) & $\Delta R$ (\AA)\\
\midrule
Mo--O 短 & {fmt_math(cn_s, cn_s_e, 2)}
  & {fmt_math(r_s, g['delr_s']['error'], 3)}
  & {fmt_math(g['sig2_s']['value'], g['sig2_s']['error'], 4)}
  & {fmt_math(g['delr_s']['value'], g['delr_s']['error'], 3)} \\
Mo--O 长 & {fmt_math(cn_l, cn_l_e, 2)}
  & {fmt_math(r_l, g['delr_l']['error'], 3)}
  & {fmt_math(g['sig2_l']['value'], g['sig2_l']['error'], 4)}
  & {fmt_math(g['delr_l']['value'], g['delr_l']['error'], 3)} \\
\midrule
Mo--O 总计 & {fmt_math(cn_s + cn_l, cn_t_e, 2)} & --- & --- & --- \\
\bottomrule
\end{{tabular}}

\section{{与无约束拟合的对比}}
\begin{{itemize}}
  \item 无约束最优 $\Delta E_0 = {free['gds']['enot']['value']:.2f} \pm {free['gds']['enot']['error']:.2f}$~eV。
  \item 约束后 $\Delta E_0 = {g['enot']['value']:.2f} \pm {g['enot']['error']:.2f}$~eV，Happiness 由 {free['happiness']:.1f}\% 降至 {con['happiness']:.1f}\%。
  \item 总配位数：{cn_s + cn_l:.2f}（无约束：{free['gds']['cn_short']['value'] + free['gds']['cn_long']['value']:.2f}）。
  \item 若希望 $\Delta E_0$ 接近 0，建议在 Athena 中将 E$_0$ 向高能方向校正约 13~eV。
\end{{itemize}}

\section{{目录结构}}
\begin{{verbatim}}
Fit-{fit_num:02d}/
  *.fpj, *.pdf          <- 根目录（检查用）
  other/               <- tex, json, log, README 等
\end{{verbatim}}

\end{{document}}
"""
    tex_path.write_text(tex, encoding="utf-8")

    xelatex = resolve_xelatex()
    for _ in range(2):
        subprocess.run(
            [
                str(xelatex),
                "-interaction=nonstopmode",
                f"-output-directory={fit_dir}",
                str(tex_path),
            ],
            check=False,
            capture_output=True,
            text=True,
        )

    organize(fit_dir)

    readme = other_dir / "README.txt"
    readme.write_text(
        f"Fit batch: Fit_{fit_num:02d}\n"
        f"Generated: {stamp}\n\n"
        f"Root: *.fpj + a-MoO3_2shell_enot10_report.pdf\n"
        f"other/: source tex, json, demeter log, LaTeX aux files\n",
        encoding="utf-8",
    )

    print(
        json.dumps(
            {
                "ok": True,
                "fit_dir": str(fit_dir),
                "pdf": str(pdf_path),
                "tex": str(tex_path),
                "other_dir": str(other_dir),
            },
            ensure_ascii=False,
        )
    )
    return 0 if pdf_path.exists() else 1


if __name__ == "__main__":
    raise SystemExit(main())