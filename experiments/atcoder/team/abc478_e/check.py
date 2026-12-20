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
    with open(sys.argv[1]) as f:
        n, conds = read_input(f.read())
    with open(sys.argv[2]) as f:
        out = f.read().split()
    if n > 7:
        print("WRONG")
        print("checker: exhaustive existence check only supports N <= 7", file=sys.stderr)
        return
    exists = any(ok(seq, conds) for seq in itertools.product(range(1, n + 1), repeat=n))
    if not out:
        print("WRONG")
        return
    if out[0] == "No":
        print("OK" if not exists else "WRONG")
        return
    if out[0] != "Yes":
        print("WRONG")
        return
    if not exists:
        print("WRONG")
        return
    try:
        seq = tuple(int(x) for x in out[1:1 + n])
    except ValueError:
        print("WRONG")
        return
    if len(seq) != n or len(out) != 1 + n:
        print("WRONG")
        return
    if any(x < 1 or x > n for x in seq):
        print("WRONG")
        return
    print("OK" if ok(seq, conds) else "WRONG")


main()
