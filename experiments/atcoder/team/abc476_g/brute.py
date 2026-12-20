import sys


def feasible(pcs, k):
    """Can the popcount sequence be split into k classes, each with strictly
    increasing popcount in index order (same as the good-sequence condition)?"""
    n = len(pcs)
    dead = set()

    def dfs(i, last):
        if i == n:
            return True
        key = (i, tuple(sorted(last)))
        if key in dead:
            return False
        p = pcs[i]
        tried = set()
        for c in range(len(last)):
            if last[c] < p and last[c] not in tried:
                tried.add(last[c])
                nl = list(last)
                nl[c] = p
                if dfs(i + 1, nl):
                    return True
        if len(last) < k:
            if dfs(i + 1, last + [p]):
                return True
        dead.add(key)
        return False

    return dfs(0, [])


def main():
    data = sys.stdin.read().split()
    t = int(data[0])
    pos = 1
    out = []
    for _ in range(t):
        L = int(data[pos])
        R = int(data[pos + 1])
        pos += 2
        pcs = [bin(x).count("1") for x in range(L, R + 1)]
        k = 1
        while not feasible(pcs, k):
            k += 1
        out.append(str(k))
    print("\n".join(out))


main()
