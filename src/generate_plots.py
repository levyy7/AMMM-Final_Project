"""Generate the plots of the results into an output folder (default: results/plots).

By default every plot is generated. Use --plots to generate only some of them.
"""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = ROOT / "results" / "plots"
DEFAULT_ALPHA_SUMMARY = ROOT / "results" / "alpha_tuning" / "summary.csv"


def plot_alpha_tuning(args):
    df = pd.read_csv(args.alpha_summary)

    sns.set_theme(style="whitegrid")
    fig, ax = plt.subplots(figsize=(10, 5))
    sns.lineplot(
        data=df, x="alpha", y="mean_gap", marker="o", color="#4c72b0", ax=ax
    )
    sns.scatterplot(
        data=df[df["best"]],
        x="alpha",
        y="mean_gap",
        s=150,
        color="#dd8452",
        edgecolor="white",
        linewidth=1.5,
        zorder=3,
        ax=ax,
    )
    ax.set(xlabel="Alpha", ylabel="Mean gap")
    fig.tight_layout()

    path = args.out_dir / "alpha_tuning.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


PLOTS = {"alpha_tuning": plot_alpha_tuning}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument(
        "--plots",
        nargs="+",
        choices=list(PLOTS),
        default=list(PLOTS),
        help="plots to generate (default: all)",
    )
    parser.add_argument(
        "--alpha-summary",
        type=Path,
        default=DEFAULT_ALPHA_SUMMARY,
        help="summary.csv of the alpha tuning, used by the alpha_tuning plot",
    )
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name in args.plots:
        path = PLOTS[name](args)
        print(f"wrote {path}")
