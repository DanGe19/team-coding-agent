import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    S = [int(x) for x in data[1:1 + n]]
    T = [int(x) for x in data[1 + n:1 + 2 * n]]

    # rank of each person by initial and target coordinate (0-based)
    oS = sorted(range(n), key=lambda i: S[i])
    oT = sorted(range(n), key=lambda i: T[i])
    rS = [0] * n
    rT = [0] * n
    for r, i in enumerate(oS):
        rS[i] = r
    for r, i in enumerate(oT):
        rT[i] = r

    # Model: the line is a sequence of persons and empty cells; each move is an
    # adjacent transposition. The answer is (#inverted pairs of persons)
    # + sum_i |(number of empty cells left of i in S) - (same in T)|.
    # empty cells left of i = coord - rank (window offset cancels in the difference).
    extra = 0
    for i in range(n):
        extra += abs((S[i] - rS[i]) - (T[i] - rT[i]))

    # inversions of the sequence of target ranks read in initial order
    rank_seq = [rT[i] for i in oS]
    tree = [0] * (n + 1)
    inv = 0
    for seen, v in enumerate(rank_seq):
        k = v + 1
        c = 0
        while k > 0:
            c += tree[k]
            k -= k & -k
        inv += seen - c
        k = v + 1
        while k <= n:
            tree[k] += 1
            k += k & -k

    print(inv + extra)


main()
