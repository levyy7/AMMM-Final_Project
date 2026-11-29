import argparse
import csv
import os
import time
from concurrent.futures import ProcessPoolExecutor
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--validation-dir", type=Path, default=DEFAULT_VALIDATION_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--step", type=float, default=0.05)
    parser.add_argument("--iters", type=int, default=100)
    parser.add_argument("--time", type=float, default=60)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--jobs", type=int, default=os.cpu_count())
    args = parser.parse_args()

    files = sorted(args.validation_dir.glob("*.dat"))
    if not files:
        parser.error(f"no .dat files in {args.validation_dir}")
    alphas = alpha_grid(args.step)

    tasks = [(f, a, args.iters, args.time, args.seed) for a in alphas for f in files]
    with ProcessPoolExecutor(args.jobs) as pool:
        results = list(pool.map(run_grasp, tasks))

    best = {}
    for (path, _, _, _, _), r in zip(tasks, results):
        if r["energy"] is not None:
            best[path] = min(best.get(path, r["energy"]), r["energy"])

    args.out_dir.mkdir(parents=True, exist_ok=True)
    runs = []
    for (path, alpha, _, _, _), r in zip(tasks, results):
        gap = None
        if r["energy"] is not None and path in best:
            gap = (r["energy"] - best[path]) / max(best[path], 1)
        runs.append(
            {
                "instance": path.name,
                "size": r["size"],
                "alpha": alpha,
                "energy": r["energy"] if r["energy"] is not None else "",
                "profit": r["profit"] if r["profit"] is not None else "",
                "time_s": round(r["time"], 4),
                "gap": round(gap, 6) if gap is not None else "",
            }
        )

    summary = []
    for a in alphas:
        rows = [r for r in runs if r["alpha"] == a]
        feasible = [r for r in rows if r["energy"] != ""]
        gaps = [r["gap"] for r in feasible if r["gap"] != ""]
        summary.append(
            {
                "alpha": a,
                "mean_gap": round(sum(gaps) / len(gaps), 6) if gaps else float("inf"),
                "mean_energy": round(
                    sum(r["energy"] for r in feasible) / len(feasible), 4
                )
                if feasible
                else "",
                "mean_time_s": round(sum(r["time_s"] for r in rows) / len(rows), 4),
                "failures": len(rows) - len(feasible),
            }
        )

    best_row = min(summary, key=lambda s: (s["failures"], s["mean_gap"]))
    for s in summary:
        s["best"] = s is best_row

    with open(args.out_dir / "runs.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(runs[0].keys()))
        writer.writeheader()
        writer.writerows(runs)

    with open(args.out_dir / "summary.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        writer.writeheader()
        writer.writerows(summary)

    print(
        f"{'alpha':>6} {'mean_gap':>10} {'mean_energy':>12} {'mean_time_s':>12} {'failures':>9}"
    )
    for s in summary:
        mark = "  <- best" if s["best"] else ""
        print(
            f"{s['alpha']:>6.2f} {s['mean_gap']:>10.6f} {str(s['mean_energy']):>12} {s['mean_time_s']:>12.4f} {s['failures']:>9}{mark}"
        )
    print(f"best alpha: {best_row['alpha']}")
    print(f"wrote {args.out_dir / 'runs.csv'} and {args.out_dir / 'summary.csv'}")
