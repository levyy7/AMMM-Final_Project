import argparse
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from heuristics.grasp import grasp
from heuristics.greedy import construct, write_solution
from heuristics.instance import Instance
from heuristics.local_search import local_search, total

DEFAULT_MODEL = Path(__file__).resolve().parent / "cplex" / "model.mod"


def solve_cplex(input_path, model_path):
    if shutil.which("oplrun") is None:
        raise RuntimeError("oplrun not found in PATH")
    result = subprocess.run(
        ["oplrun", str(model_path), str(input_path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"oplrun failed:\n{result.stdout}{result.stderr}")
    blocks = []
    for line in result.stdout.replace("\r", "").splitlines():
        match = re.fullmatch(r"(\d+) (\d+)", line)
        if match:
            blocks.append((int(match[1]), int(match[2])))
    return sorted(blocks) if blocks else None


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument(
        "--algo", choices=["greedy", "ls", "grasp", "cplex"], required=True
    )
    parser.add_argument("--alpha", type=float, default=0.3)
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
            sol = solve_cplex(args.input, args.model)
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
