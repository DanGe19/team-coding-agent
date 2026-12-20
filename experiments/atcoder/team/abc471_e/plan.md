# ABC471_E - Sum of Square of Sum: plan

Status: COMPLETE (all three samples checked by hand).

## (1) Restatement
- N balls with values A_i (1 <= A_i <= 1e9). For every K-subset S, score = (sum of A_i over S)^2. Output the sum of scores over all C(N,K) subsets, mod 998244353.
- N up to 2e5, 1 <= K <= N.

## (2) Observations
- Expand the square: (sum_{i in S} A_i)^2 = sum_{i in S} A_i^2 + sum_{i != j, both in S} A_i A_j.
- Each fixed i is in C(N-1, K-1) subsets; each ordered pair (i, j), i != j, is in C(N-2, K-2) subsets.
- With S1 = sum A_i and S2 = sum A_i^2 (both mod p): sum over ordered pairs i != j of A_i A_j = S1^2 - S2 (mod p).
- So answer = S2 * C(N-1, K-1) + (S1^2 - S2) * C(N-2, K-2) (mod p).
- Convention: C(n, r) = 0 when r < 0 or r > n. For K = 1, the cross term is 0 (C(N-2, -1) = 0).

## (3) Algorithm
1. Read N, K, A. Reduce each A_i mod p first.
2. Compute S1 and S2 mod p.
3. Precompute factorials and inverse factorials up to N (mod p).
4. Output the formula above. Complexity O(N).

## (4) Walk-through
- Sample 1 (N=3, K=2, A = 1 10 100): S1 = 111, S2 = 10101. C(2,1) = 2, C(1,0) = 1. Result = 2*10101 + (111^2 - 10101)*1 = 20202 + 2220 = 22422. Expected 22422.
- Sample 2 (N=5, K=2, A = 10 10 20 20 20): S1 = 80, S2 = 1400. C(4,1) = 4, C(3,0) = 1. Result = 4*1400 + (6400 - 1400) = 5600 + 5000 = 10600. Expected 10600.
- Sample 3 (N=2, K=1, A = p, p with p = 998244353): S2 = 2p^2 = 0 mod p. C(1,0) = 1. Result 0. The cross term has C(0,-1) = 0. Expected 0.

## (5) Tricky cases
- K = 1: cross term must be zero (do not index factorial of -1).
- K = N: C(N-2, N-2) = 1 and C(N-1, N-1) = 1; fine.
- N = 1 (so K = 1) is allowed: the cross term needs C(-1, -1), which must be treated as 0 (any C with negative n or negative r is 0). The answer is then A_1^2 mod p.
- Values up to 1e9: reduce mod p before squaring, or use Python big ints.
- Multiplicities of equal values are handled automatically.
