import sys
import numpy as np

def expected_matches(N, L):
    # Optimal expected number of matched pairs (unit value per pair).
    # State (u, s): u = pairs with both cards hidden, s = known single cards whose partner
    # is hidden, life vector over l = 0..L.  Hidden cards h = s + 2u strictly decrease each step,
    # so states are processed in increasing h.
    V = {}
    zero = np.zeros(L + 1)
    one_shift = np.zeros(L + 1)     # 1 for life >= 2 : free match after a mismatch needs life left
    one_shift[2:] = 1.0

    def shift(vec):
        out = np.zeros(L + 1)
        out[1:] = vec[:-1]
        return out

    for h in range(0, 2 * N + 1):
        for u in range(0, N + 1):
            s = h - 2 * u
            if s < 0 or u + s > N:
                continue
            if h == 0:
                V[(u, s)] = zero
                continue
            cands = []
            # Option A: reveal two hidden cards (first one hidden, second hidden or known single)
            if h >= 2:
                g = h - 1
                term = np.zeros(L + 1)
                if s >= 1:
                    # first card is the partner of a known single: match it with the known card
                    term += (s / h) * (1.0 + V[(u, s - 1)])
                if u >= 1:
                    t = (1.0 / g) * (1.0 + V[(u - 1, s)])          # second card is partner of first
                    if s >= 1:
                        t = t + (s / g) * (one_shift + shift(V[(u - 1, s)]))  # partner of an old single
                    if u >= 2:
                        t = t + (2 * (u - 1) / g) * shift(V[(u - 2, s + 2)])  # another fresh pair
                    term += (2 * u / h) * t
                cands.append(term)
            if s >= 1:
                # Option B: first card is a known single, second is hidden
                t = (1.0 / h) * (1.0 + V[(u, s - 1)])
                if s - 1 >= 1:
                    t = t + ((s - 1) / h) * (one_shift + shift(V[(u, s - 1)]))
                if u >= 1:
                    t = t + (2 * u / h) * shift(V[(u - 1, s + 1)])
                cands.append(t)
                # Option C: first card fresh (hidden), second is a known single (mismatch)
                if u >= 1:
                    cands.append((2 * u / h) * shift(V[(u - 1, s + 1)]))
            res = cands[0]
            for c in cands[1:]:
                res = np.maximum(res, c)
            res[0] = 0.0
            V[(u, s)] = res
    return float(V[(N, 0)][L])

def main():
    data = sys.stdin.read().split()
    n = int(data[0]); L = int(data[1])
    A = [int(x) for x in data[2:2 + n]]
    E = expected_matches(n, L)
    ans = sum(A) * E / n
    print("%.10f" % ans)

main()
