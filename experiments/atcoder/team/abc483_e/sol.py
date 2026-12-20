import sys
from itertools import combinations
import numpy as np


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    m = int(data[1])
    raw = b"".join(data[2:2 + n])
    codes = (np.frombuffer(raw, dtype=np.uint8).reshape(n, m).astype(np.int64) - 97)

    def pairs_sharing(T):
        # key: positions in T become wildcard (value 26), others keep their letter
        key = np.zeros(n, dtype=np.int64)
        for pos in range(m):
            col = np.full(n, 26, dtype=np.int64) if pos in T else codes[:, pos]
            key = key * 27 + col
        _, cnt = np.unique(key, return_counts=True)
        cnt = cnt.astype(np.int64)
        return int((cnt * (cnt - 1) // 2).sum())

    X0 = pairs_sharing(())
    X1 = 0
    for T in combinations(range(m), 1):
        X1 += pairs_sharing(T)
    X2 = 0
    for T in combinations(range(m), 2):
        X2 += pairs_sharing(T)

    c0 = X0
    c1 = X1 - m * c0
    c2 = X2 - (m * (m - 1) // 2) * c0 - (m - 1) * c1
    print(c0 + c1 + c2)


main()
