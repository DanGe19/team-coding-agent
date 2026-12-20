import sys
import numpy as np


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    arr = np.array(data[1:1 + 2 * n], dtype=np.int64).reshape(n, 2)
    A_all = arr[:, 0].copy()
    B_all = arr[:, 1].copy()
    pos = 1 + 2 * n
    q = int(data[pos]); pos += 1
    xs = np.array(data[pos:pos + q], dtype=np.int64)
    X = int(xs.max()) if q > 0 else 0

    ans = np.zeros(q, dtype=np.int64)

    # Per distinct modulus b with m items: either a periodic table of size b
    # evaluated at the queries (cost ~ b + q), or step events (cost ~ m * X / b).
    order = np.argsort(B_all, kind='stable')
    Bs_sorted = B_all[order]
    As_sorted = A_all[order]
    uniq, starts, counts = np.unique(Bs_sorted, return_index=True, return_counts=True)
    use_event = np.zeros(uniq.size, dtype=bool)
    for gi in range(uniq.size):
        b = int(uniq[gi]); m = int(counts[gi])
        ev = m * (X // b + 1)
        use_event[gi] = not (ev > (b + q) // 2)
    # periodic groups
    per_idx = np.nonzero(~use_event)[0]
    for gi in per_idx.tolist():
        b = int(uniq[gi]); st = int(starts[gi]); m = int(counts[gi])
        sel = As_sorted[st:st + m]
        cnt = np.bincount(sel, minlength=b).astype(np.int64)
        sumA = int(sel.sum())
        suf = np.zeros(b + 1, dtype=np.int64)
        suf[:b] = np.cumsum(cnt[::-1])[::-1]
        r = np.arange(b, dtype=np.int64)
        H = r * m + sumA - b * suf[b - r]
        ans += H[xs % b]

    # event groups: step function via batched difference array
    ev_mask_items = np.repeat(use_event, counts)
    Al = As_sorted[ev_mask_items]
    Bl = Bs_sorted[ev_mask_items]
    nL = int(Al.size)
    if nL:
        sumAL = int(Al.sum())
        K = (X + Al) // Bl  # k = 1..K gives thresholds k*B - A in [1, X]
        W = np.zeros(X + 2, dtype=np.float64)
        CH = 20_000_000
        i = 0
        cumK = np.cumsum(K)
        total_events = int(cumK[-1])
        if total_events > 0:
            start_item = 0
            while start_item < nL:
                base = int(cumK[start_item - 1]) if start_item > 0 else 0
                end_item = int(np.searchsorted(cumK, base + CH, side='right'))
                if end_item <= start_item:
                    end_item = start_item + 1
                end_item = min(end_item, nL)
                Kc = K[start_item:end_item]
                tot = int(Kc.sum())
                if tot > 0:
                    rep_idx = np.repeat(np.arange(start_item, end_item), Kc)
                    offs = np.cumsum(Kc) - Kc
                    k = np.arange(tot, dtype=np.int64) - np.repeat(offs, Kc) + 1
                    t = k * Bl[rep_idx] - Al[rep_idx]
                    w = Bl[rep_idx].astype(np.float64)
                    W += np.bincount(t, weights=w, minlength=X + 2)[:X + 2]
                start_item = end_item
        Wpre = np.rint(np.cumsum(W)).astype(np.int64)  # W(x) = sum of diff up to x
        ans += nL * xs + sumAL - Wpre[xs]

    sys.stdout.write('\n'.join(map(str, ans.tolist())) + '\n')


main()
