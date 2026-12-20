import sys
from itertools import permutations


def main():
    data = sys.stdin.read().split()
    N = int(data[0])
    K = int(data[1])
    S = data[2:2 + N]
    best = -1
    # every ordered choice of K distinct strings covers all subsets and orders
    for p in permutations(range(N), K):
        s = ''.join(S[i] for i in p)
        v = int(s)
        if v > best:
            best = v
    # print as a plain integer, so no extra leading zeros
    print(str(best))


main()
