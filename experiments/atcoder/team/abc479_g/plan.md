# ABC479_G Tuning — plan (status: COMPLETE, verify numerically by tester)

## 1. Restatement
Points P_i = (A_i, B_i), N points, |A_i|,|B_i| <= 1e6, 2 <= N <= 2e5. Choose rationals c_i, d_i so that the shifted points Q_i = (A_i+c_i, B_i+d_i) satisfy (A_i+c_i)(B_j+d_j) = (A_j+c_j)(B_i+d_i) for all i,j, i.e. all Q_i are pairwise parallel (zero vector parallel to everything). Minimize sum_i (|c_i|+|d_i|) = sum_i L1(P_i, Q_i). Output the minimum as reduced p/q (q>0; output "0 1" if zero).

## 2. Key observations
(a) The parallel condition means: there is one line L through the origin (direction (p,q)) such that every Q_i lies on L (the origin counts as on every line). So cost = min over one line L through origin of sum_i dist_L1(P_i, L), where each point is independently moved to its best point on L. Each point gets its own parameter t_i, no coupling.
(b) For a fixed direction (p,q) != (0,0), point (A,B): cost_i = min_t (|A - t p| + |B - t q|). This convex piecewise-linear function in t has breakpoints t=A/p and t=B/q; its minimum is at a breakpoint (the function tends to infinity along the line when (p,q) != 0). Evaluating both breakpoints gives cost_i = |A q - B p| / max(|p|,|q|). (Check: at t=A/p the cost is |B - Aq/p| = |Bp-Aq|/|p|; at t=B/q it is |A-Bp/q| = |Aq-Bp|/|q|; the min is the one with larger denominator. If p or q is 0 the formula still holds.)
(c) Hence F(p,q) = sum_i |A_i q - B_i p| / max(|p|,|q|). F is invariant under scaling (p,q) -> k(p,q), so normalize max(|p|,|q|) = 1. Two families cover all directions:
  - Family 1: p = 1, q = s with s in [-1, 1]: F(s) = sum_i |A_i s - B_i| = sum_{A_i != 0} |A_i| * |s - B_i/A_i| + sum_{A_i = 0} |B_i|.
  - Family 2: q = 1, p = t with t in [-1, 1]: F(t) = sum_i |A_i - B_i t| = sum_{B_i != 0} |B_i| * |t - A_i/B_i| + sum_{B_i = 0} |A_i|.
  (Sign of p or q is covered by s, t ranging over [-1,1].)
(d) Each family is a weighted-L1 median problem: minimize sum w_i |x - v_i| over x in [-1,1], with w_i = |A_i| (resp |B_i|) > 0 and v_i = B_i/A_i (resp A_i/B_i) rational. Unconstrained minimizer = weighted median m of the v_i. The constrained minimizer is clamp(m, -1, 1) (convexity). Zero-weight points contribute a constant, added separately.

## 3. Algorithm
1. Read N, A, B.
2. For each family (1 and 2): build list of (v_i, w_i) for points with nonzero weight, as exact fractions (num, den) with den > 0. Constant C = sum of |B_i| (family 1, A_i=0) or sum of |A_i| (family 2, B_i=0).
3. Sort by v (exact: compare fractions by cross multiplication; in Python either key=Fraction (slower) or sort by float then fix ties with exact comparison; ints are <= 1e6 so cross products <= 1e12, exact in Python ints). Note values are only needed up to order.
4. Weighted median: total W = sum of weights; find first index k where prefix weight >= W/2 (use 2*prefix >= W to stay integral). m = v_k.
5. Candidate x = clamp(m, -1, 1): if m > 1 use 1, if m < -1 use -1, else m. Also to be safe evaluate the two clamp endpoints ±1 as extra candidates only if needed (not needed by convexity, but cheap).
6. Evaluate F at x = u/v exactly: F = (sum_i |A_i * u - B_i * v|) / |v| (family 1, x = u/v ⇒ s = u/v, |A s - B| = |A u - B v| / |v|), similarly for family 2. Compute the numerator as a Python int (magnitudes ~1e6*1e6*2 per term, sum up to 2e5 terms: ~4e17, fine in Python). Add constant C scaled by |v| (C*|v|) to the numerator. Result fraction = numer / |v|.
7. Candidate fractions from both families (and their 4 sign choices are covered since s in [-1,1]): take the minimum as Fraction; reduce with gcd. Output p q with q > 0. If numerator is 0 output "0 1".
Complexity: O(N log N) for sorting, O(N) for evaluation. Python fine with sys.stdin.buffer; avoid per-element Fraction objects in the hot loop (use integer cross-multiplication key trick, or sort by key = (num, den) using a comparator built once).

## 4. Sample 1 walk-through (N=3, A=(4,1,-8), B=(3,1,-6))
Family 1 (x = s): weights |A| = 4,1,8; v = B/A = 3/4, 1, 6/8=3/4. Constant: none (all A nonzero).
Weighted median: total W=13; sorted v: 3/4 (w4), 3/4 (w8), 1 (w1). Prefix: 4, 12 (>=6.5 at 3/4). m = 3/4, inside [-1,1].
F(3/4) numerator with u=3, v=4: |4*3 - 3*4| + |1*3 - 1*4| + |-8*3 - (-6)*4| = |12-12| + |3-4| + |-24+24| = 0 + 1 + 0 = 1; divided by |v|=4 gives 1/4. Matches expected answer 1/4 (the sample says c=(0,0,0), d=(0,-1/4,0) achieves 1/4).
Family 2 gives values >= 1/4 presumably; min = 1/4 -> output "1 4". 

## 5. Tricky cases
- Answer 0: all points on one line through origin (e.g. sample 2: points (2,3),(2,3) are on a line): F=0 at the right s. Output "0 1".
- A_i = 0 or B_i = 0: those points have zero weight in one family; handled by constant term. Points with both A_i=B_i=0 are impossible? Not forbidden by constraints: (0,0) point has cost 0 always; contributes nothing (both families give 0 for it). Make sure it is not put into the sort list with zero weight/undefined v.
- Ties in weighted median: any index with prefix >= half works since clamp/convexity makes value equal.
- Clamp: m may be outside [-1,1] (e.g. |B/A| > 1); then the constrained optimum is at the endpoint ±1, not at m.
- Big numerator: up to ~2e5 * 2e12 ~ 4e17, still Python int; reduce by gcd(num, den).
- Sign: fractions with negative values; keep den positive by normalizing (if v<0 flip both signs of numerator and denominator in the fraction, or use the cross-multiplication comparator which handles signs if den>0 always).
- Sample 3 expected 635454493436/120459: tester should check this, it is the strongest test of the reduction.
