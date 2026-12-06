import argparse
import sys
import time
from pathlib import Path

from instance.instance import Instance
from solvers.cplex.solver import DEFAULT_MODEL, solve_cplex
from solvers.heuristics.grasp import grasp
from solvers.heuristics.greedy import construct, write_solution
from solvers.heuristics.local_search import local_search, total

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument(
        "--algo", choices=["greedy", "ls", "grasp", "cplex"], required=True
    )
    # tune_alpha.py: every alpha from ~0.2 to 1.0 performs the same; 0.5 sits in the
    # middle of that range, while the RCL still follows the greedy cost
    parser.add_argument(
        "--alpha", type=float, default=0.25
    )  # Best alpha found in tune_alpha.py
    parser.add_argument("--iters", type=int, default=100)
    parser.add_argument("--time", type=float, default=60)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument(
        "--model",
        type=Path,
        default=DEFAULT_MODEL,
        help="OPL model used by --algo cplex",
    )
    args = parser.parse_args()

    inst = Instance.from_path(args.input)
    start = time.time()
    try:
        if args.algo == "greedy":
            sol = construct(inst)
        elif args.algo == "ls":
            sol = construct(inst)
            if sol is not None:
                sol = local_search(inst, sol)
        elif args.algo == "cplex":
            sol = solve_cplex(inst, args.model)
        else:
            sol = grasp(inst, args.alpha, args.iters, args.time, args.seed)
    except RuntimeError as err:
        print(f"Error: {err}", file=sys.stderr)
        sys.exit(1)
    elapsed = time.time() - start

    if sol is None:
        print(f"{args.algo}: no solution  time={elapsed:.3f}s")
    else:
        write_solution(args.output, sol)
        e, p = total(inst, sol)
        print(f"{args.algo}: energy={e} profit={p} time={elapsed:.3f}s")
