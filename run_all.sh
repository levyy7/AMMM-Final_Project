#!/usr/bin/env bash
# Usage: ./run_all.sh [data_dir] [out_csv]
#        (default data_dir: data/sample, default out_csv: results/run_all.csv)
# Runs every algorithm of src/main.py on every instance:
#   - greedy, ls, and cplex once (deterministic)
#   - grasp with SEEDS seeds
# Optional env vars: MODEL, SEEDS, OUT_DIR
#   e.g. SEEDS=5 MODEL=path/to/model.mod ./run_all.sh data/sample

set -uo pipefail

MAIN="src/main.py"
CHECKER="src/checker.py"
MODEL="${MODEL:-src/solvers/cplex/model.mod}"
DATA_DIR="${1:-data/sample}"
OUT_CSV="${2:-results/run_all.csv}"
OUT_DIR="${OUT_DIR:-output}"
SEEDS="${SEEDS:-25}"

for f in "$MAIN" "$CHECKER" "$MODEL"; do
  [[ -f "$f" ]] || { echo "Error: '$f' not found" >&2; exit 1; }
done
if ! command -v oplrun >/dev/null 2>&1; then
  echo "Error: oplrun not found in PATH" >&2
  exit 1
fi

# Collect the .dat instances (project.<number>.dat, n<size>_<id>.dat, ...), sorted naturally
mapfile -t FILES < <(find "$DATA_DIR" -maxdepth 1 -type f -name '*.dat' | sort -V)

if [[ ${#FILES[@]} -eq 0 ]]; then
  echo "No .dat files found in '$DATA_DIR'" >&2
  exit 1
fi

mkdir -p "$(dirname "$OUT_CSV")"
for algo in greedy ls grasp cplex; do
  mkdir -p "$OUT_DIR/$algo"
done
echo "instance,algorithm,seed,status,energy,profit,time_s" > "$OUT_CSV"

ERR_FILE=$(mktemp)
trap 'rm -f "$ERR_FILE"' EXIT

# 3 single-run algorithms (greedy, ls, cplex) + SEEDS runs for grasp
TOTAL=$(( ${#FILES[@]} * (3 + SEEDS) ))
RUN=0
OK=0
NO_SOL=0
FAILED=0

RE_OK='energy=([0-9]+) profit=([0-9]+) time=([0-9.]+)s'
RE_TIME='time=([0-9.]+)s'

# run_one <dat> <algo> <seed>   (seed is empty for deterministic algorithms)
run_one() {
  local dat="$1" algo="$2" seed="$3"
  local name label sol out rc status="" energy="" profit="" time_s="" detail=""
  name=$(basename "$dat")
  label="$algo${seed:+ seed=$seed}"
  sol="$OUT_DIR/$algo/${name%.dat}${seed:+.$seed}.sol"
  rm -f "$sol"

  local args=("$MAIN" "$dat" "$sol" --algo "$algo")
  if [[ -n "$seed" ]]; then args+=(--seed "$seed"); fi
  if [[ "$algo" == cplex ]]; then args+=(--model "$MODEL"); fi

  out=$(python3 "${args[@]}" 2>"$ERR_FILE"); rc=$?
  RUN=$((RUN + 1))

  if [[ $rc -ne 0 ]]; then
    status="error"
    detail=$(tr '\n' ' ' < "$ERR_FILE" | cut -c1-200)
    FAILED=$((FAILED + 1))
  elif [[ $out =~ $RE_OK ]]; then
    energy=${BASH_REMATCH[1]}
    profit=${BASH_REMATCH[2]}
    time_s=${BASH_REMATCH[3]}
    status="ok"
    if ! detail=$(python3 "$CHECKER" "$dat" "$sol" 2>&1); then
      status="invalid"
      detail=$(tail -n 1 <<< "$detail")
      FAILED=$((FAILED + 1))
    else
      OK=$((OK + 1))
      detail="energy=$energy profit=$profit time=${time_s}s"
    fi
  elif [[ $out =~ $RE_TIME ]]; then
    time_s=${BASH_REMATCH[1]}
    status="no_solution"
    detail="time=${time_s}s"
    NO_SOL=$((NO_SOL + 1))
  else
    status="parse_error"
    detail=$(tr '\n' ' ' <<< "$out" | cut -c1-200)
    FAILED=$((FAILED + 1))
  fi

  echo "[$RUN/$TOTAL] $name $label: $status $detail"
  echo "$name,$algo,$seed,$status,$energy,$profit,$time_s" >> "$OUT_CSV"
}

for dat in "${FILES[@]}"; do
  echo "=== $(basename "$dat") ==="
  run_one "$dat" greedy ""
  run_one "$dat" ls ""
  for ((seed = 1; seed <= SEEDS; seed++)); do
    run_one "$dat" grasp "$seed"
  done
  run_one "$dat" cplex ""
done

echo
echo "Summary: $OK ok, $NO_SOL no solution, $FAILED failed out of $RUN runs in ${SECONDS}s"
echo "Results written to $OUT_CSV"
[[ $FAILED -eq 0 ]]
