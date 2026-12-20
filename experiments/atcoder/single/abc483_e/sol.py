import sys
from collections import Counter
from itertools import combinations


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0]); m = int(data[1])
    S = [data[2 + i] for i in range(n)]

    # Z: pairs with distance 0
    exact = Counter(S)
    Z = sum(c * (c - 1) // 2 for c in exact.values())

    # erase exactly one position: pairs agreeing on all others
    sum1 = 0
    for i in range(m):
        cnt = Counter(s[:i] + s[i + 1:] for s in S)
        sum1 += sum(c * (c - 1) // 2 for c in cnt.values())
    # pairs with distance exactly 1 are counted once in sum1 and m times in Z
    O = sum1 - m * Z

    # erase exactly two positions
    sum2 = 0
    for i, j in combinations(range(m), 2):
        cnt = Counter(s[:i] + s[i + 1:j] + s[j + 1:] for s in S)
        sum2 += sum(c * (c - 1) // 2 for c in cnt.values())
    # each equal pair is counted C(m,2) times, each distance-1 pair (m-1) times
    s2 = m * (m - 1) // 2
    P2 = sum2 - s2 * Z - (m - 1) * O
    print(Z + O + P2)


main()
