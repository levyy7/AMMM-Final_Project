# AMMM Final Project: Manufacturing Plant Problem

A machine is scheduled over `N` periods. It runs in blocks of `L` to `U` consecutive
periods, separated by at least one OFF period. The goal is to collect a profit of at
least `T` with the lowest possible energy. We solve the problem in four ways:

- an exact ILP model (CPLEX / OPL);
- a greedy constructive heuristic;
- greedy followed by a local search;
- GRASP (randomized greedy and local search, repeated).

## Repository layout

```
src/
  main.py                      solve one instance with one method
  checker.py                   check that a solution is feasible
  generate_data.py             generate one random instance
  tune_alpha.py                tune the GRASP alpha on the validation set
  generate_plots.py            make the plots of the report
  instance/                    instance class and random instance generator
  solvers/cplex/model.mod      OPL model
  solvers/cplex/solver.py      runs the OPL model with oplrun
  solvers/heuristics/          greedy, local search and GRASP
data/
  sample/                      the 6 instances given with the statement (with solutions)
  validation/                  60 instances used to tune alpha
  test/                        2500 instances used to compare the methods
results/
  solutions/<method>/          the solution of every test instance, for every method
  run_all.csv                  energy, profit and time of every run on the test set
  alpha_tuning/                runs and summary of the alpha tuning
  plots/                       the plots of the report
generate_instances.sh          generate a test set (25 instances per size 1..100)
run_all.sh                     run every method on a folder of instances
```

## Requirements

- Python 3.12 or newer. The solvers and the generator only use the standard library.
  The plots need `seaborn` (which installs `matplotlib` and `pandas`):
  `pip install seaborn`, or `uv sync` with [uv](https://docs.astral.sh/uv/).
- IBM ILOG CPLEX Optimization Studio, with `oplrun` in the `PATH` (only for the
  CPLEX method and `run_all.sh`).

All commands below are run from the repository root.

## File formats

An instance is an OPL data file:

```
N = 6;
L = 2;
U = 5;
T = 14;

P = [ 1 9 1 3 4 5 ];
E = [ 1 2 2 3 3 3 ];
```

A solution has one line `a b` per block, meaning the machine is ON from period `a` to
period `b` (both included, counted from 1). An empty file means that the machine is
never turned on (possible only when `T = 0`). If a method finds no solution, no file
is written.

## Solving an instance

```
python3 src/main.py <instance.dat> <solution.sol> --algo {greedy,ls,grasp,cplex}
```

Options:

| Option | Default | Meaning |
|---|---|---|
| `--alpha` | 0.25 | GRASP: RCL parameter (0 = greedy, 1 = random) |
| `--iters` | 100 | GRASP: number of iterations |
| `--time` | 60 | GRASP: time limit in seconds |
| `--seed` | 1 | GRASP: random seed |
| `--model` | `src/solvers/cplex/model.mod` | CPLEX: OPL model |

It prints the energy, profit and running time. To check a solution:

```
python3 src/checker.py <instance.dat> <solution.sol>
```

Example:

```
python3 src/main.py data/sample/project.1.dat out.sol --algo grasp --seed 3
python3 src/checker.py data/sample/project.1.dat out.sol
```

The OPL model can also be run directly:
`oplrun src/solvers/cplex/model.mod data/sample/project.1.dat`.

## Reproducing the results

### 1. Instances

The instances are already in `data/`. Each name is `n<N>_<seed>.dat`, and the
generator is deterministic, so any instance can be regenerated from its name:

```
python3 src/generate_data.py --size 100 --seed 1341791196 --out-dir data/test
```

To generate a new set: `./generate_instances.sh <out_dir>` (25 instances for each size
from 1 to 100, with random seeds). The validation set has 10 instances for each size
in {10, 20, 40, 60, 80, 100}, made with `generate_data.py --size <N> --out-dir data/validation`.

### 2. Tuning alpha

```
python3 src/tune_alpha.py --seeds 30
```

Runs GRASP with every alpha in {0, 0.05, ..., 1} and 30 seeds on every validation
instance, in parallel (`--jobs`, default: all cores), and writes
`results/alpha_tuning/runs.csv` and `summary.csv`. The selected value is 0.25.

### 3. Comparing the methods

```
OUT_DIR=results/solutions ./run_all.sh data/test results/run_all.csv
```

Runs greedy, local search and CPLEX once, and GRASP with 25 seeds (`SEEDS`), on every
test instance. Every solution is checked with `checker.py`. It writes one line per run
to `results/run_all.csv` and the solutions to `results/solutions/<method>/`. This
takes several hours, because every run is a separate process.

`results/solutions/` contains the solutions of the 2500 test instances for greedy,
local search and CPLEX, and for GRASP with seed 1 (`<name>.1.sol`). The other GRASP
seeds can be reproduced with `--seed`. GRASP is deterministic for a given seed,
because it never reaches its time limit on these instances.

### 4. Plots

```
python3 src/generate_plots.py
```

Reads `results/alpha_tuning/summary.csv` and `results/run_all.csv`, and writes the
plots to `results/plots/`.
