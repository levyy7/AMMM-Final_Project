"""Tune the GRASP alpha on the validation instances.

Every (instance, alpha) pair is run with several seeds, because a single run of a
randomized algorithm is mostly noise.

The gap of a run is measured against the best energy found for that instance by any
alpha and seed. Gaps are averaged only over the (instance, seed) pairs that every alpha
solved, so all alphas are compared on exactly the same runs: first over the seeds of
each instance, then over the instances. Failures (no feasible solution in the whole
GRASP run) are reported separately as a rate.

The best alpha is the one with the lowest mean gap among those whose failure rate is
within --fail-tol of the lowest failure rate. Every other alpha is compared with it
instance by instance (paired): if its mean difference to the best is within two
standard errors, it is marked as tied, because the data cannot tell them apart.
"""

import argparse
import csv
import math
import os
import statistics
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import timedelta
from pathlib import Path

from instance.instance import Instance
from solvers.heuristics.grasp import grasp
from solvers.heuristics.local_search import total

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VALIDATION_DIR = ROOT / "data" / "validation"
DEFAULT_OUT_DIR = ROOT / "results" / "alpha_tuning"


def run_grasp(task):
    path, alpha, iters, time_limit, seed = task
    inst = Instance.from_path(path)
    start = time.time()
    sol = grasp(inst, alpha, iters, time_limit, seed)
    elapsed = time.time() - start
    if sol is None:
        return {"size": inst.N, "energy": None, "profit": None, "time": elapsed}
    e, p = total(inst, sol)
    return {"size": inst.N, "energy": e, "profit": p, "time": elapsed}


def alpha_grid(step):
    steps = round(1 / step)
    return [round(i * step, 10) for i in range(steps + 1)]


def summarize(alphas, runs, fail_tol):
    # (instance, seed) pairs solved by every alpha: the common ground for the gaps
    common = None
    for a in alphas:
        solved = {
            (r["instance"], r["seed"])
            for r in runs
            if r["alpha"] == a and r["energy"] is not None
        }
        common = solved if common is None else common & solved
    instances = sorted({i for i, _ in common})

    # per alpha and instance: mean gap over the seeds of that instance in the common set
    gaps = defaultdict(list)
    for r in runs:
        if (r["instance"], r["seed"]) in common:
            gaps[r["alpha"], r["instance"]].append(r["gap"])
    inst_gap = {
        a: {i: statistics.mean(gaps[a, i]) for i in instances} for a in alphas
    }

    summary = []
    for a in alphas:
        rows = [r for r in runs if r["alpha"] == a]
        shared = [r for r in rows if (r["instance"], r["seed"]) in common]
        failures = sum(1 for r in rows if r["energy"] is None)
        summary.append(
            {
                "alpha": a,
                "runs": len(rows),
                "failures": failures,
                "fail_rate": round(failures / len(rows), 6),
                "mean_gap": statistics.mean(inst_gap[a].values())
                if instances
                else None,
                "diff_vs_best": None,
                "diff_margin": None,
                "mean_energy": round(statistics.mean(r["energy"] for r in shared), 4)
                if shared
                else None,
                "mean_time_s": round(statistics.mean(r["time_s"] for r in rows), 4),
            }
        )

    min_fail = min(s["fail_rate"] for s in summary)
    eligible = {
        s["alpha"]
        for s in summary
        if s["mean_gap"] is not None and s["fail_rate"] <= min_fail + fail_tol
    }
    candidates = [s for s in summary if s["alpha"] in eligible]
    best = min(candidates, key=lambda s: s["mean_gap"]) if candidates else None

    for s in summary:
        s["best"] = s is best
        s["tied"] = False
        if best is None or s["mean_gap"] is None:
            continue
        # paired comparison with the best alpha, instance by instance
        diffs = [inst_gap[s["alpha"]][i] - inst_gap[best["alpha"]][i] for i in instances]
        diff = statistics.mean(diffs)
        margin = (
            2 * statistics.stdev(diffs) / math.sqrt(len(diffs)) if len(diffs) > 1 else 0.0
        )
        s["diff_vs_best"] = round(diff, 6)
        s["diff_margin"] = round(margin, 6)
        s["tied"] = s["alpha"] in eligible and diff <= margin
    for s in summary:
        if s["mean_gap"] is not None:
            s["mean_gap"] = round(s["mean_gap"], 6)
    return summary, best, len(instances), len(common)


def write_csv(path, rows):
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        for r in rows:
            writer.writerow({k: "" if v is None else v for k, v in r.items()})


def pct(x):
    return "-" if x is None else f"{100 * x:.3f}%"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--validation-dir", type=Path, default=DEFAULT_VALIDATION_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--step", type=float, default=0.05)
    parser.add_argument("--iters", type=int, default=100)
    parser.add_argument("--time", type=float, default=60)
    parser.add_argument("--seed", type=int, default=1, help="first seed")
    parser.add_argument(
        "--seeds", type=int, default=5, help="seeds per (instance, alpha) pair"
    )
    parser.add_argument(
        "--fail-tol",
        type=float,
        default=0.02,
        help="an alpha can only be picked as best if its failure rate is at most "
        "this much above the lowest failure rate",
    )
    parser.add_argument("--jobs", type=int, default=os.cpu_count())
    args = parser.parse_args()

    files = sorted(args.validation_dir.glob("*.dat"))
    if not files:
        parser.error(f"no .dat files in {args.validation_dir}")
    alphas = alpha_grid(args.step)
    seeds = list(range(args.seed, args.seed + args.seeds))

    tasks = [
        (f, a, args.iters, args.time, s) for a in alphas for s in seeds for f in files
    ]
    print(
        f"running {len(tasks)} runs ({len(files)} instances x {len(alphas)} alphas "
        f"x {len(seeds)} seeds) on {args.jobs} jobs"
    )
    results = []
    start = time.time()
    step = max(1, len(tasks) // 20)
    with ProcessPoolExecutor(args.jobs) as pool:
        for r in pool.map(run_grasp, tasks, chunksize=4):
            results.append(r)
            done = len(results)
            if done % step == 0 or done == len(tasks):
                elapsed = time.time() - start
                eta = elapsed / done * (len(tasks) - done)
                print(
                    f"  {done}/{len(tasks)} runs ({100 * done / len(tasks):.0f}%) "
                    f"elapsed {timedelta(seconds=round(elapsed))} "
                    f"eta {timedelta(seconds=round(eta))}",
                    flush=True,
                )

    best_energy = {}
    for (path, _, _, _, _), r in zip(tasks, results):
        if r["energy"] is not None:
            best_energy[path] = min(best_energy.get(path, r["energy"]), r["energy"])

    runs = []
    for (path, alpha, _, _, seed), r in zip(tasks, results):
        gap = None
        if r["energy"] is not None:
            gap = (r["energy"] - best_energy[path]) / max(best_energy[path], 1)
        runs.append(
            {
                "instance": path.name,
                "size": r["size"],
                "alpha": alpha,
                "seed": seed,
                "energy": r["energy"],
                "profit": r["profit"],
                "time_s": round(r["time"], 4),
                "gap": round(gap, 6) if gap is not None else None,
            }
        )

    summary, best, n_inst, n_pairs = summarize(alphas, runs, args.fail_tol)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.out_dir / "runs.csv", runs)
    write_csv(args.out_dir / "summary.csv", summary)

    print(
        f"{len(files)} instances x {len(seeds)} seeds, {args.iters} iterations per run"
    )
    print(
        f"{'alpha':>6} {'fail_rate':>10} {'mean_gap':>10} {'vs best (± 2 SE)':>20} "
        f"{'mean_time_s':>12}"
    )
    for s in summary:
        mark = "  <- best" if s["best"] else ("  ~ tied" if s["tied"] else "")
        vs = (
            "-"
            if s["diff_vs_best"] is None
            else f"{100 * s['diff_vs_best']:+.3f}% ± {100 * s['diff_margin']:.3f}%"
        )
        print(
            f"{s['alpha']:>6.2f} {100 * s['fail_rate']:>9.1f}% {pct(s['mean_gap']):>10} "
            f"{vs:>20} {s['mean_time_s']:>12.4f}{mark}"
        )
    print(
        f"gaps compared on {n_pairs} (instance, seed) pairs from {n_inst} instances, "
        "the runs that every alpha solved"
    )
    if best is None:
        print("no alpha solved a common set of runs; cannot pick a best alpha")
    else:
        tied = [s["alpha"] for s in summary if s["tied"] and not s["best"]]
        print(f"best alpha: {best['alpha']}")
        print(
            "tied with the best (within 2 standard errors): "
            + (" ".join(str(a) for a in tied) if tied else "none")
        )
    print(f"wrote {args.out_dir / 'runs.csv'} and {args.out_dir / 'summary.csv'}")
