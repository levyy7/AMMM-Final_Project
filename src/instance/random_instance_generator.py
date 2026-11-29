from math import ceil
from random import Random

from instance.instance import Instance

MAX_ENERGY_CONSUMPTION = 10
MIN_PROFIT_THRESHOLD_FACTOR = 0.75  # tightness: T is drawn from [ALPHA * P_max, P_max]


def generate_instance(size: int, seed: int) -> Instance:
    rng = Random(seed)
    N = size
    U = rng.randint(1, N)
    L = rng.randint(1, U)

    E: list[int] = [rng.randint(0, MAX_ENERGY_CONSUMPTION) for _ in range(N)]
    P: list[int] = [
        max(0, round(rng.gauss(E[i], 2))) for i in range(N)
    ]  # We make the profit correlated with the energy consumption

    # Exact max profit via DP.
    # dp[k] = best profit so far where k = current ON-run length (k = 0 means OFF)
    NEG = float("-inf")
    dp = [NEG] * (U + 1)
    dp[0] = 0
    for p in P:
        new = [NEG] * (U + 1)
        new[0] = max(dp[0], *dp[L:])  # stay OFF, or turn OFF after a run of length >= L
        new[1] = dp[0] + p  # start a new run
        for k in range(1, U):  # extend a run (never beyond U)
            new[k + 1] = dp[k] + p
        dp = new

    P_max = max(dp[0], *dp[L:])  # must end OFF, or end a run of length >= L

    T = rng.randint(ceil(MIN_PROFIT_THRESHOLD_FACTOR * P_max), P_max)

    return Instance(N, L, U, T, P, E)
