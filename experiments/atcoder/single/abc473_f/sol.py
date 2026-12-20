import sys

def main():
    data = sys.stdin.buffer.read().split()
    pos = 0
    n = int(data[pos]); pos += 1
    s = data[pos].decode(); pos += 1
    q = int(data[pos]); pos += 1
    size = 1
    while size < n:
        size *= 2
    INF = 1 << 60
    sm = [0] * (2 * size)
    mp = [INF] * (2 * size)
    for i, ch in enumerate(s):
        v = 1 if ch == 'A' else -1
        sm[size + i] = v
        mp[size + i] = v
    for i in range(size - 1, 0, -1):
        l = 2 * i
        r = l + 1
        sm[i] = sm[l] + sm[r]
        a = mp[l]
        b = sm[l] + mp[r]
        mp[i] = a if a < b else b
    out = []
    for _ in range(q):
        t = data[pos]; pos += 1
        if t == b'1':
            i = int(data[pos]) - 1
            c = data[pos + 1].decode()
            pos += 2
            v = 1 if c == 'A' else -1
            p = size + i
            sm[p] = v
            mp[p] = v
            p >>= 1
            while p:
                l = 2 * p
                r = l + 1
                sm[p] = sm[l] + sm[r]
                a = mp[l]
                b = sm[l] + mp[r]
                mp[p] = a if a < b else b
                p >>= 1
        else:
            l = int(data[pos]) - 1
            r = int(data[pos + 1]) - 1
            pos += 2
            # ordered combine: left accumulator (ls, lm), right accumulator (rs, rm)
            ls = 0; lm = INF
            rs = 0; rm = INF
            lo = l + size
            hi = r + size + 1
            while lo < hi:
                if lo & 1:
                    # left acc = left acc + node lo
                    b = ls + mp[lo]
                    if b < lm:
                        lm = b
                    ls += sm[lo]
                    lo += 1
                if hi & 1:
                    hi -= 1
                    # right acc = node hi + right acc
                    a = mp[hi]
                    b = sm[hi] + rm
                    rm = a if a < b else b
                    rs = sm[hi] + rs
                lo >>= 1
                hi >>= 1
            # total = left acc + right acc
            b = ls + rm
            total_min = lm if lm < b else b
            out.append("Yes" if total_min >= 0 else "No")
    sys.stdout.write("\n".join(out) + "\n")

main()
