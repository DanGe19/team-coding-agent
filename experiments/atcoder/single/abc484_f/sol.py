import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0]); q = int(data[1])
    A = [int(x) for x in data[2:2 + n]]
    size = 1
    while size < n:
        size *= 2
    # node: bad flag and common value (0 = no fixed value yet)
    bad = [0] * (2 * size)
    val = [0] * (2 * size)
    for i in range(n):
        if A[i] != -1:
            val[size + i] = A[i]

    def pull(p):
        l = 2 * p; r = l + 1
        lv = val[l]; rv = val[r]
        bad[p] = 1 if (bad[l] or bad[r] or (lv and rv and lv != rv)) else 0
        val[p] = lv if lv else rv

    for p in range(size - 1, 0, -1):
        pull(p)

    out = []
    pos = 2 + n
    for _ in range(q):
        t = data[pos]
        if t == b'1':
            i = int(data[pos + 1]) - 1
            x = int(data[pos + 2])
            pos += 3
            p = size + i
            val[p] = x if x != -1 else 0
            p >>= 1
            while p >= 1:
                pull(p)
                p >>= 1
        else:
            l = int(data[pos + 1]) - 1
            r = int(data[pos + 2]) - 1
            pos += 3
            lo = l + size; hi = r + size + 1
            b = 0; v = 0
            while lo < hi:
                if lo & 1:
                    b |= bad[lo]
                    if val[lo]:
                        if v and v != val[lo]:
                            b = 1
                        v = v or val[lo]
                    lo += 1
                if hi & 1:
                    hi -= 1
                    b |= bad[hi]
                    if val[hi]:
                        if v and v != val[hi]:
                            b = 1
                        v = v or val[hi]
                lo >>= 1; hi >>= 1
            out.append('No' if b else 'Yes')
    sys.stdout.write('\n'.join(out) + ('\n' if out else ''))


main()
