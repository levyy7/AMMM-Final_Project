import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = ROOT / "results" / "plots"
DEFAULT_ALPHA_SUMMARY = ROOT / "results" / "alpha_tuning" / "summary.csv"
DEFAULT_RESULTS = ROOT / "results" / "run_all.csv"

SQUARE = (5, 5)
# run times are written with 3 decimals, so 0.000 is possible and would break a log scale
MIN_TIME = 5e-4

ALGOS = {
    "greedy": ("Greedy", "#4c72b0", "o"),
    "ls": ("Greedy + LS", "#dd8452", "s"),
    "grasp": ("GRASP", "#55a868", "^"),
    "cplex": ("CPLEX", "#c44e52", "D"),
}


def plot_alpha_tuning(args):
    df = pd.read_csv(args.alpha_summary)
    tied = df[df["tied"] & ~df["best"]]
    other = df[~df["tied"]]
    best = df[df["best"]]

    sns.set_theme(style="whitegrid")
    fig, (ax_gap, ax_fail) = plt.subplots(
        2,
        1,
        figsize=(10, 6.5),
        sharex=True,
        gridspec_kw={"height_ratios": [2, 1]},
        layout="constrained",
    )

    # top: mean gap; points coloured by whether they are tied with the best alpha
    ax_gap.plot(df["alpha"], df["mean_gap"], color="#4c72b0", linewidth=2, zorder=1)
    for data, color, size, label in (
        (other, "#9a9a9a", 60, "worse than best"),
        (tied, "#4c72b0", 60, "tied with best (within noise)"),
        (best, "#dd8452", 160, f"best (alpha = {best['alpha'].iloc[0]:g})"),
    ):
        ax_gap.scatter(
            data["alpha"],
            data["mean_gap"],
            s=size,
            color=color,
            edgecolor="white",
            linewidth=1.5,
            zorder=3,
            label=label,
        )
    ax_gap.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=1))
    ax_gap.set(ylabel="Mean gap")
    ax_gap.set_ylim(bottom=0)
    ax_gap.legend(frameon=False, loc="upper right")

    # bottom: share of runs without any feasible solution
    ax_fail.bar(df["alpha"], df["fail_rate"], width=0.035, color="#9a9a9a")
    ax_fail.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax_fail.set(xlabel="Alpha", ylabel="Runs without\nfeasible solution")
    ax_fail.set_xticks([round(0.1 * i, 1) for i in range(11)])

    fig.align_ylabels((ax_gap, ax_fail))

    path = args.out_dir / "alpha_tuning.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


# ----------------------------------------------------------------------------
# helpers for the method comparison plots (run_all.csv)
# ----------------------------------------------------------------------------


def load_runs(args):
    """Read run_all.csv and add the columns size, ok and gap."""
    df = pd.read_csv(args.results)

    size = df["instance"].str.extract(r"^n(\d+)_")[0]
    if size.isna().any():
        bad = df.loc[size.isna(), "instance"].iloc[0]
        raise ValueError(
            f"cannot read the size from instance name '{bad}' "
            "(expected n<size>_<id>.dat)"
        )
    df["size"] = size.astype(int)
    df["ok"] = df["status"] == "ok"

    other = df.loc[~df["ok"] & (df["status"] != "no_solution"), "status"]
    if not other.empty:
        print(
            "warning: runs with a status other than ok / no_solution: "
            f"{other.value_counts().to_dict()}"
        )

    best = df[df["ok"]].groupby("instance")["energy"].min()
    ref = df["instance"].map(best)
    df["gap"] = (df["energy"] - ref) / ref.clip(lower=1)
    df.loc[~df["ok"], "gap"] = float("nan")
    return df


def per_instance(df):
    """One row per (instance, method), averaging the GRASP seeds first."""
    return df.groupby(["instance", "size", "algorithm"], as_index=False).agg(
        fail_rate=("ok", lambda s: 1 - s.mean()),
        gap=("gap", "mean"),  # over the runs that found a solution
        time_s=("time_s", "mean"),
    )


def solved_by_all(inst, name):
    """Keep only the instances for which every method found a solution."""
    solved = inst[inst["gap"].notna()]
    counts = solved.groupby("instance")["algorithm"].nunique()
    keep = counts[counts == inst["algorithm"].nunique()].index
    print(
        f"  {name}: {len(keep)} of {inst['instance'].nunique()} instances "
        "solved by every method"
    )
    return inst[inst["instance"].isin(keep)]


def binned(inst, column, bin_size):
    """Mean of column per (method, size bin); x position is the mean size of the bin."""
    d = inst.assign(bin=(inst["size"] - 1) // bin_size)
    return d.groupby(["algorithm", "bin"], as_index=False).agg(
        size=("size", "mean"), **{column: (column, "mean")}
    )


def new_fig():
    sns.set_theme(style="whitegrid")
    return plt.subplots(figsize=SQUARE)


def draw_lines(ax, data, column, clip=None):
    for algo, (label, color, marker) in ALGOS.items():
        d = data[data["algorithm"] == algo]
        if d.empty:
            continue
        y = d[column] if clip is None else d[column].clip(lower=clip)
        ax.plot(
            d["size"],
            y,
            marker=marker,
            color=color,
            label=label,
            linewidth=1.5,
            markersize=5,
            markeredgecolor="white",
        )


def save(fig, args, name):
    fig.tight_layout()
    path = args.out_dir / f"{name}.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_failure_rate(args):
    inst = per_instance(load_runs(args))
    data = binned(inst, "fail_rate", args.bin_size)

    fig, ax = new_fig()
    draw_lines(ax, data, "fail_rate")
    ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    ax.set_ylim(bottom=-0.01)
    ax.set(xlabel="Instance size N", ylabel="Failure rate")
    ax.legend()
    return save(fig, args, "failure_rate")


def plot_quality_gap(args):
    inst = solved_by_all(per_instance(load_runs(args)), "quality_gap")
    data = binned(inst, "gap", args.bin_size)

    fig, ax = new_fig()
    draw_lines(ax, data, "gap")
    ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    ax.set(xlabel="Instance size N", ylabel="Mean gap")
    ax.legend()
    return save(fig, args, "quality_gap")


def plot_time_scaling(args):
    inst = solved_by_all(per_instance(load_runs(args)), "time_scaling")
    data = binned(inst, "time_s", args.bin_size)

    fig, ax = new_fig()
    draw_lines(ax, data, "time_s", clip=MIN_TIME)
    ax.set_yscale("log")
    ax.set(xlabel="Instance size N", ylabel="Mean time (s)")
    ax.legend()
    return save(fig, args, "time_scaling")


def plot_quality_vs_time(args):
    inst = solved_by_all(per_instance(load_runs(args)), "quality_vs_time")
    overall = inst.groupby("algorithm")[["gap", "time_s"]].mean()
    bins = binned(inst, "gap", args.bin_size).merge(
        binned(inst, "time_s", args.bin_size)[["algorithm", "bin", "time_s"]],
        on=["algorithm", "bin"],
    )

    fig, ax = new_fig()
    for algo, (label, color, marker) in ALGOS.items():
        if algo not in overall.index:
            continue
        b = bins[bins["algorithm"] == algo]
        ax.scatter(
            b["time_s"].clip(lower=MIN_TIME),
            b["gap"],
            s=18,
            color=color,
            marker=marker,
            alpha=0.35,
            edgecolor="none",
        )
        ax.scatter(
            max(overall.loc[algo, "time_s"], MIN_TIME),
            overall.loc[algo, "gap"],
            s=110,
            color=color,
            marker=marker,
            edgecolor="white",
            linewidth=1.5,
            zorder=3,
            label=label,
        )
    ax.set_xscale("log")
    ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    ax.set(xlabel="Mean time (s)", ylabel="Mean gap")
    ax.legend()
    return save(fig, args, "quality_vs_time")


PLOTS = {
    "alpha_tuning": plot_alpha_tuning,
    "failure_rate": plot_failure_rate,
    "quality_gap": plot_quality_gap,
    "time_scaling": plot_time_scaling,
    "quality_vs_time": plot_quality_vs_time,
}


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
    parser.add_argument(
        "--results",
        type=Path,
        default=DEFAULT_RESULTS,
        help="run_all.csv with the runs of every method, used by the other plots",
    )
    parser.add_argument(
        "--bin-size",
        type=int,
        default=5,
        help="number of consecutive instance sizes grouped into one point (default: 5)",
    )
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name in args.plots:
        try:
            path = PLOTS[name](args)
        except FileNotFoundError as e:
            print(f"skipped {name}: {e.filename} not found")
            continue
        print(f"wrote {path}")
