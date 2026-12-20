import itertools
import sys


def read_input(text):
    data = text.split()
    n, q = int(data[0]), int(data[1])
    conds = []
    pos = 2
    for _ in range(q):
        conds.append((int(data[pos]), int(data[pos + 1]), int(data[pos + 2])))
        pos += 3
    return n, conds


def ok(seq, conds):
    for t, u, v in conds:
        if t == 0:
            if not seq[u - 1] <= seq[v - 1]:
                return False
        else:
            if not seq[u - 1] < seq[v - 1]:
                return False
    return True


def main():
    n, conds = read_input(sys.stdin.read())
    # exhaustive search: only usable for small N (N <= 7)
    for seq in itertools.product(range(1, n + 1), repeat=n):
        if ok(seq, conds):
            print("Yes")
            print(*seq)
            return
    print("No")


main()
