import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    k = int(data[1])
    strs = [x.decode() for x in data[2:2 + n]]

    def key(s):
        return (s * 20)[:20]

    # Top-K by (length desc, lexicographic desc): the unique maximum-total-length choice.
    order = sorted(strs, key=lambda s: (len(s), s), reverse=True)
    top = order[:k]
    x = top[-1]                      # K-th element: smallest of the boundary length
    lk = len(x)
    top_sorted = sorted(top, key=key, reverse=True)

    cands = [top_sorted]
    # For a length l < l_K, the best choice swaps x for the lexicographically largest string of length l.
    best_by_len = {}
    for s in strs:
        l = len(s)
        if l < lk:
            cur = best_by_len.get(l)
            if cur is None or s > cur:
                best_by_len[l] = s
    for l, f in best_by_len.items():
        lst = list(top_sorted)
        lst.remove(x)
        lst.append(f)
        lst.sort(key=key, reverse=True)
        cands.append(lst)

    best = None
    for lst in cands:
        t = "".join(lst).lstrip("0")
        if t == "":
            t = "0"
        if best is None or (len(t), t) > (len(best), best):
            best = t
    sys.stdout.write(best + "\n")


main()
