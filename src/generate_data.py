import argparse
import random
from pathlib import Path

from instance.random_instance_generator import generate_instance

DEFAULT_OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "synthetic"

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--size", type=int, required=True)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()

    seed = args.seed if args.seed is not None else random.randrange(2**32)
    inst = generate_instance(args.size, seed)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    path = args.out_dir / f"n{args.size}_{seed}.dat"
    inst.to_dat(path)
    print(f"wrote {path}")
