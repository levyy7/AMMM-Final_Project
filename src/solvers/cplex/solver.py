import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from instance.instance import Instance

DEFAULT_MODEL = Path(__file__).resolve().parent / "model.mod"


def solve_cplex(inst: Instance, model_path=DEFAULT_MODEL) -> list[tuple[int, int]]:
    if shutil.which("oplrun") is None:
        raise RuntimeError("oplrun not found in PATH")
    with tempfile.TemporaryDirectory() as tmp:
        dat_path = Path(tmp) / "instance.dat"
        inst.to_dat(dat_path)
        result = subprocess.run(
            ["oplrun", str(model_path), str(dat_path)],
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
