import re
from dataclasses import dataclass, field


def parse_input_file(filepath):
    with open(filepath, "r") as f:
        content = f.read()

    # Dictionary to hold scalar integer values
    scalars = {}
    for var_name in ["N", "L", "U", "T"]:
        match = re.search(r"^\s*" + var_name + r"\s*=\s*(\d+)", content, re.MULTILINE)
        if not match:
            raise ValueError(f"Could not find integer value for variable '{var_name}'")
        scalars[var_name] = int(match.group(1))

    # Extract single-line or multi-line array for P
    p_match = re.search(r"P\s*=\s*\[(.*?)\]", content, re.DOTALL)
    if not p_match:
        raise ValueError("Could not find array 'P'")
    p_list = [int(x) for x in re.findall(r"\b\d+\b", p_match.group(1))]

    # Extract multi-line matrix/array block for E
    e_match = re.search(r"E\s*=\s*\[(.*?)\];", content, re.DOTALL)
    if not e_match:
        raise ValueError("Could not find array 'E'")
    e_list = [int(x) for x in re.findall(r"\b\d+\b", e_match.group(1))]

    return (scalars["N"], scalars["L"], scalars["U"], scalars["T"], p_list, e_list)


@dataclass(frozen=True)
class Instance:
    N: int
    L: int
    U: int
    T: int
    P: list
    E: list
    preP: list = field(init=False)
    preE: list = field(init=False)

    def __post_init__(self):
        preP = [0] * (self.N + 1)
        preE = [0] * (self.N + 1)
        for i in range(1, self.N + 1):
            preP[i] = preP[i - 1] + self.P[i - 1]
            preE[i] = preE[i - 1] + self.E[i - 1]
        object.__setattr__(self, "preP", preP)
        object.__setattr__(self, "preE", preE)

    @classmethod
    def from_path(cls, path):
        N, L, U, T, P, E = parse_input_file(path)
        return cls(N, L, U, T, P, E)

    def profit(self, a, b):
        return self.preP[b] - self.preP[a - 1]

    def energy(self, a, b):
        return self.preE[b] - self.preE[a - 1]

    def candidates(self):
        result = []
        for length in range(self.L, self.U + 1):
            for a in range(1, self.N - length + 2):
                b = a + length - 1
                result.append((a, b))
        return result

    def to_dat(self, path):
        with open(path, "w") as f:
            f.write(f"N = {self.N};\n")
            f.write(f"L = {self.L};\n")
            f.write(f"U = {self.U};\n")
            f.write(f"T = {self.T};\n")
            f.write(f"P = [{' '.join(map(str, self.P))}];\n")
            f.write(f"E = [{' '.join(map(str, self.E))}];\n")


if __name__ == "__main__":
    inst = Instance.from_path("data/sample/project.1.dat")
    print(inst.N, inst.L, inst.U, inst.T)
    print(inst.P)
    print(inst.profit(1, 4), inst.energy(1, 4))
    print(len(inst.candidates()))
