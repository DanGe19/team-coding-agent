import sys

def solve(n, k, S):
    # value = int(concatenation). Fix the comparator-first string f of the chosen set;
    # the rest is the longest-first greedy selection among strings after f in sorted order.
    # score = (length of f + rest) - (leading zeros of f); maximise score, then the string.
    if not any(s.strip('0') for s in S):
        return '0'
    order = sorted(S, key=lambda s: (s * (20 // len(s) + 1))[:20], reverse=True)
    cnt = [0] * 11
    cands = []  # (sig, p)
    for p in range(n - 1, -1, -1):
        f = order[p]
        if sum(cnt) >= k - 1 and f.strip('0'):
            need = k - 1
            tot = len(f)
            for l in range(10, 0, -1):
                if need <= 0:
                    break
                t = min(cnt[l], need)
                tot += t * l
                need -= t
            if need == 0:
                z = len(f) - len(f.lstrip('0'))
                cands.append((tot - z, p))
        cnt[len(f)] += 1
    if not cands:
        return '0'
    maxsig = max(c[0] for c in cands)
    # among max-score candidates, keep representatives (see notes in reasoning)
    groups = {}
    for sg, p in cands:
        if sg != maxsig:
            continue
        fs = order[p].lstrip('0')
        groups.setdefault(len(fs), []).append((fs, order[p], p))
    reps = []
    for gl, items in groups.items():
        maxfs = max(it[0] for it in items)
        earliest = {}
        for fs, f, p in items:
            if fs != maxfs:
                continue
            if f not in earliest or p < earliest[f]:
                earliest[f] = p
        reps.extend(earliest.values())

    def build(p):
        cnt2 = [0] * 11
        for q in range(p + 1, n):
            cnt2[len(order[q])] += 1
        need = [0] * 11
        rem = k - 1
        for l in range(10, 0, -1):
            t = min(cnt2[l], rem)
            need[l] = t
            rem -= t
        parts = [order[p]]
        for q in range(p + 1, n):
            s = order[q]
            if need[len(s)] > 0:
                need[len(s)] -= 1
                parts.append(s)
        return ''.join(parts).lstrip('0') or '0'

    best = None
    for p in reps:
        st = build(p)
        if best is None or st > best:
            best = st
    return best

def main():
    data = sys.stdin.read().split()
    n = int(data[0]); k = int(data[1])
    S = data[2:2 + n]
    sys.stdout.write(solve(n, k, S) + "\n")

main()
