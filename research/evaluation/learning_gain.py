"""Learning-outcome analysis for the Mole Concept pilot (PRD §15.4, §15.7).

Input: research/datasets/pilot_scores.csv with one row per participant:
    participant_id,group,pre,post,max_score,completion_minutes,satisfaction_1to5
    group ∈ {A_traditional, B_visualization, C_full}  (or any labels; 2–4 groups supported)

Outputs (research/results/): learning_gain_summary.json, learning_gain.png
Metrics: learning gain (post − pre), normalized gain g = (post − pre)/(max − pre),
mean, SD, 95% CI (t-distribution), and a group comparison:
  * 2 groups → Welch's t-test and Mann–Whitney U
  * ≥3 groups → one-way ANOVA and Kruskal–Wallis
The script refuses to run on the template (no rows) — it never invents data.
Small pilots are for feasibility/usability only, not conclusive evidence (PRD §15.3).

Usage: python research/evaluation/learning_gain.py [path/to/scores.csv]
Requires: pandas, numpy, scipy, matplotlib.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]


def ci95(x: np.ndarray) -> tuple[float, float]:
    if len(x) < 2:
        return (float("nan"), float("nan"))
    m, se = x.mean(), stats.sem(x)
    h = se * stats.t.ppf(0.975, len(x) - 1)
    return (round(m - h, 3), round(m + h, 3))


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "research/datasets/pilot_scores.csv"
    df = pd.read_csv(path)
    if df.empty:
        sys.exit(f"{path} has no participant rows yet. Collect pilot data first (see research/experiment_design).")
    df["gain"] = df["post"] - df["pre"]
    denom = (df["max_score"] - df["pre"]).replace(0, np.nan)
    df["normalized_gain"] = df["gain"] / denom
    summary = {"n_total": int(len(df)), "groups": {}}
    for g, d in df.groupby("group"):
        summary["groups"][g] = {
            "n": int(len(d)),
            "pre_mean": round(d["pre"].mean(), 3), "post_mean": round(d["post"].mean(), 3),
            "gain_mean": round(d["gain"].mean(), 3), "gain_sd": round(d["gain"].std(ddof=1), 3) if len(d) > 1 else None,
            "gain_ci95": ci95(d["gain"].to_numpy()),
            "normalized_gain_mean": round(d["normalized_gain"].mean(), 3),
            "completion_minutes_mean": round(d["completion_minutes"].mean(), 1) if "completion_minutes" in d else None,
            "satisfaction_mean": round(d["satisfaction_1to5"].mean(), 2) if "satisfaction_1to5" in d else None,
        }
    groups = [d["normalized_gain"].dropna().to_numpy() for _, d in df.groupby("group")]
    tests = {}
    if len(groups) == 2 and all(len(x) >= 2 for x in groups):
        t = stats.ttest_ind(*groups, equal_var=False)
        u = stats.mannwhitneyu(*groups)
        tests = {"welch_t": {"t": round(t.statistic, 3), "p": round(t.pvalue, 4)},
                 "mann_whitney_u": {"U": float(u.statistic), "p": round(u.pvalue, 4)}}
    elif len(groups) >= 3 and all(len(x) >= 2 for x in groups):
        f = stats.f_oneway(*groups)
        k = stats.kruskal(*groups)
        tests = {"anova": {"F": round(f.statistic, 3), "p": round(f.pvalue, 4)},
                 "kruskal_wallis": {"H": round(k.statistic, 3), "p": round(k.pvalue, 4)}}
    summary["tests_on_normalized_gain"] = tests
    summary["caveat"] = "Pilot-scale study: report as feasibility evidence, not as conclusive proof of effectiveness."
    out = ROOT / "research/results"
    out.mkdir(exist_ok=True)
    (out / "learning_gain_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    names = list(summary["groups"])
    means = [summary["groups"][n]["normalized_gain_mean"] for n in names]
    cis = [summary["groups"][n]["gain_ci95"] for n in names]
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(names, means, color="#0891b2", width=0.55)
    for i, (_, d) in enumerate(df.groupby("group")):
        ax.scatter(np.full(len(d), i) + np.random.default_rng(0).uniform(-.12, .12, len(d)), d["normalized_gain"],
                   color="#0f172a", s=14, zorder=3)
    ax.set_ylabel("Normalized learning gain g")
    ax.set_title("Mole concept pilot — normalized gain by group (points = participants)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "learning_gain.png", dpi=160)
    print(json.dumps(summary, indent=2, ensure_ascii=False), "\nCIs of raw gain:", cis)


if __name__ == "__main__":
    main()
