# ABC483_G: Qualification (plan, status: PARTIAL)

## 1. Task
T <= 2e5 test cases. Each gives N (2 <= N <= 1e6) and K (1 <= K <= N/2); sum of N <= 1e6. Over all pairs of permutations (P, Q) of size N, compute the sum of f(P, Q), where f = number of persons chosen by method 1 but not by method 2. Output mod 998244353. Time limit 2 s. Sample: (3,1) -> 6, (6,3) -> 0, (9,2) -> 982675409, (483,101) -> 845255482.

## 2. Established reduction
R1 (linearity and symmetry). Sum of f = N * (number of (P,Q) with person 1 in S1 and not in S2). By symmetry every person gives the same count. Write a = P_1 and b = Q_1. Then the total is N * sum over a, b of cnt(a, b), where cnt(a, b) counts (P, Q) with P_1 = a, Q_1 = b that satisfy the condition.
Notation: X = {j : P_j <= K} (chosen by method 1 first stage), Y = {j : Q_j <= K} (method 2 first stage).
R2 (membership). Person i = 1 is in S1 iff a <= K, or (a > K and #{j not in X : Q_j < b} <= K - 1).
Person i is in S2 iff b <= K, or (b > K and #{j not in Y : P_j < a} <= K - 1).
So "in S1 and not in S2" needs:
- a > K (shown below) and b > K;
- (3) #{j not in X : Q_j < b} <= K - 1;
- (4) #{j not in Y : P_j < a} >= K.
R3 (case a <= K gives 0). If a <= K, then #{j not in Y: P_j < a} <= a - 1 < K, so condition (4) fails. Hence only a, b in (K, N] contribute.
R4 (reformulation with s, u, v). Let s = |X ∩ Y|, and let R be the set of other persons (not person 1) with P > K and Q > K; |R| = N - 1 - 2K + s. Let u = #{j in R : P_j < a} (P in (K, a)) and v = #{j in R : Q_j < b} (Q in (K, b)). Then, since the non-X persons with Q < b are exactly Y\X (all have Q <= K) plus those in R with Q < b, condition (3) is v <= s - 1, and similarly condition (4) is u >= s. So the conditions are u >= s and v <= s - 1.

## 3. Still missing (why PARTIAL)
The remaining work is to count, for each (a, b) in (K, N] and each s, the number of permutation pairs with these u and v conditions, and then sum over a, b and s efficiently. Specifically:
- the count for P and for Q factorise given s, but the coupling through R (which persons are in R) must be handled with binomials and falling factorials;
- the sum over a, b must collapse to something like a closed form or an O(N) sum per test. N * K per test is too slow for sum N = 1e6 with T up to 2e5 unless precomputed;
- no closed form has been derived yet.

## 4. Suggested route for the coder
1. Write a brute force over all (P, Q) for N <= 5 (N!^2 = 14400) and N = 6 (518400) to check R1-R4 and get reference values. Check: N = 3, K = 1 must give 6.
2. Derive the counting formula for cnt(a, b) from R4 and verify it against the brute force for small N before optimising.
3. Only then seek a fast summation (precomputed factorials modulo 998244353 up to 1e6, and a closed form for the sum over a, b).

## 5. Tricky cases
- K = N/2 exactly (X and Y then cover half the persons each).
- Modular arithmetic: answer mod 998244353, and N * (count) must be reduced mod p.
- T up to 2e5 with small N: per-test work must be O(N) or O(1) with precomputed tables.
