import sys

sys.setrecursionlimit(100000)


def main():
    # Exact expectimax over the posterior.
    # Cards with equal values are interchangeable, so a state is:
    #   R   : sorted tuple of value-indices of revealed cards still on the table
    #   rem : tuple, rem[v] = number of still-unrevealed cards carrying value v
    #   life
    # Unrevealed cards are a uniformly random arrangement of the rem multiset.
    data = sys.stdin.read().split()
    N = int(data[0])
    L = int(data[1])
    A = [int(x) for x in data[2:2 + N]]
    vals = sorted(set(A))
    K = len(vals)
    memo = {}

    def E(R, rem, life):
        if life == 0:
            return 0.0
        U = sum(rem)
        if len(R) + U == 0:
            return 0.0
        key = (R, rem, life)
        if key in memo:
            return memo[key]
        best = -1.0
        i_opts = [('r', a) for a in sorted(set(R))]
        if U > 0:
            i_opts.append(('u', None))
        for kind, a in i_opts:
            if kind == 'r':
                outs = [(a, 1.0, R, rem)]
            else:
                outs = []
                for v in range(K):
                    if rem[v] > 0:
                        rem1 = list(rem)
                        rem1[v] -= 1
                        Rv = tuple(sorted(R + (v,)))
                        outs.append((v, rem[v] / U, Rv, tuple(rem1)))
            total = 0.0
            for vi, p, Rv, rem1 in outs:
                U1 = sum(rem1)
                Rl = list(Rv)
                Rl.remove(vi)          # remove the chosen card i itself
                Rother = tuple(Rl)
                j_opts = [('r', w) for w in sorted(set(Rother))]
                if U1 > 0:
                    j_opts.append(('u', None))
                bestj = -1.0
                for jk, w in j_opts:
                    if jk == 'r':
                        if w == vi:
                            Rn = list(Rother)
                            Rn.remove(vi)
                            val = vals[vi] + E(tuple(sorted(Rn)), rem1, life)
                        else:
                            val = E(Rv, rem1, life - 1)
                    else:
                        val = 0.0
                        for w2 in range(K):
                            if rem1[w2] == 0:
                                continue
                            q = rem1[w2] / U1
                            rem2 = list(rem1)
                            rem2[w2] -= 1
                            rem2 = tuple(rem2)
                            if w2 == vi:
                                Rn = list(Rv)
                                Rn.remove(vi)
                                val += q * (vals[vi] + E(tuple(sorted(Rn)), rem2, life))
                            else:
                                val += q * E(tuple(sorted(Rv + (w2,))), rem2, life - 1)
                    if val > bestj:
                        bestj = val
                total += p * bestj
            if total > best:
                best = total
        memo[key] = best
        return best

    ans = E((), tuple([2] * K), L)
    print("%.10f" % ans)


main()
