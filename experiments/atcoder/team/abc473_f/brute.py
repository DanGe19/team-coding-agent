import sys


def main():
    d = sys.stdin.read().split()
    p = 0
    n = int(d[p]); p += 1
    s = list(d[p]); p += 1
    q = int(d[p]); p += 1

    # Every string reachable from "" with length <= n, found by BFS over the
    # two insertion operations (lengths never decrease, so capping at n is safe).
    reach = {""}
    frontier = {""}
    while frontier:
        new = set()
        for t in frontier:
            for pos in range(len(t) + 1):
                for ins in ("A", "AB"):
                    if len(t) + len(ins) > n:
                        continue
                    u = t[:pos] + ins + t[pos:]
                    if u not in reach:
                        reach.add(u)
                        new.add(u)
        frontier = new

    out = []
    for _ in range(q):
        typ = d[p]
        if typ == "1":
            i = int(d[p + 1]); c = d[p + 2]; p += 3
            s[i - 1] = c
        else:
            l = int(d[p + 1]); r = int(d[p + 2]); p += 3
            t = "".join(s[l - 1:r])
            out.append("Yes" if t in reach else "No")
    print("\n".join(out))


main()
