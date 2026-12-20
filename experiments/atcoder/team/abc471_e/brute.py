import sys
from itertools import combinations

MOD = 998244353


def main():
    data = sys.stdin.read().split()
    N = int(data[0])
    K = int(data[1])
    A = [int(x) for x in data[2:2 + N]]
    total = 0
    for c in combinations(range(N), K):
        s = 0
        for i in c:
            s += A[i]
        total += s * s
    print(total % MOD)


main()
