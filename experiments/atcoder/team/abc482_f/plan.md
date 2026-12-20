# ABC482_F: Mod M Divisor (plan, status: PARTIAL)

## 1. Task
Given N (1 <= N <= 1e14) and M (1 <= M <= 4e5). For each k = 0..M-1, find the minimum positive integer t such that some positive divisor x of N^t has x ≡ k (mod M); print -1 if no such t exists. Output M lines. Time limit 2 s.

## 2. Observations that are established
O1. Write N = prod p_i^{v_i} over the r distinct primes of N (r <= 12, since the product of the first 13 primes exceeds 1e14). A positive x divides N^t iff x = prod p_i^{e_i} with 0 <= e_i <= t * v_i. So x must be composed only of primes of N.
O2. For a fixed x, the least t that works is cost(x) = max(1, max_i ceil(e_i / v_i)). The answer for k is the minimum of cost(x) over all such x with x ≡ k (mod M). The max(1, .) handles t >= 1 (x = 1 has cost 1).
O3. Only residues matter. For each prime p_i and each residue s mod M, let E_i[s] be the smallest e >= 0 with p_i^e ≡ s (mod M). Taking the smallest exponent for each residue is optimal, because cost is monotone in e. So the problem is a min-max product over the multiplicative monoid Z/MZ: g_i[r'] = min over (r, s) with r*s ≡ r' of max(g_{i-1}[r], ceil(E_i[s] / v_i)), starting from g_0 = {1: 0}. The answer is max(1, g_r[k]), or -1 if infinite.
O4. Factorisation of N up to 1e14: trial division up to 1e7 is too slow in pure Python. Use Miller-Rabin plus Pollard rho, or trial division by primes up to 1e7 from a sieve (fast only with numpy).

## 3. Missing piece (why PARTIAL)
The min-max product in O3 is the hard part. A naive implementation costs O(M^2) per prime (M residues times up to M residues of powers), about 1.6e11 for M = 4e5, which is far too slow. Threshold form: for a threshold t, the set of achievable residues is the product set of A_{i,t} = {p_i^e mod M : e <= t * v_i}. Computing that product as a bitset costs about |A| * M per prime. Neither the bound on the answer t nor an efficient way to compute the product has been worked out. Specifically missing:
(a) an argument that the answer t, or the exponents that matter, are bounded by something like the multiplicative order of the primes mod M (preperiod + period, at most about M), so that the search can stop;
(b) a method to compute the min-max product faster than O(M^2) per prime, for example by exploiting that p^e mod M is eventually periodic, or that a prime dividing M has a short nilpotent tail;
(c) confirmation that a single prime (r = 1) reduces to: k = p^e mod M for the smallest e, then t = max(1, ceil(e / v)). This case is fully determined and can be used as a check.

## 4. Suggested route for the coder (not yet verified)
1. Factor N. Write a brute force: for t = 1..T_small, enumerate the divisors of N^t, reduce mod M, and record the first t at which each residue appears. Use it as ground truth for small N, M.
2. Implement the single-prime case directly from O3.
3. Only then attempt the general case with the missing piece resolved.

## 5. Sample walk-through (checks O1-O3)
Sample 1: N = 6 = 2 * 3, v_2 = v_3 = 1, M = 7.
- k = 0: no divisor of 6^t is a multiple of 7. Output -1.
- k = 1: x = 1, cost 1. Output 1.
- k = 3: x = 3, cost ceil(1/1) = 1. Output 1.
- k = 4: x = 4 = 2^2, cost 2. Output 2.
- k = 5: 2^a 3^b ≡ 5 (mod 7). Options: (a, b) = (0, 5) cost 5; (1, 3) cost 3; (2, 1) cost max(2, 1) = 2. Minimum 2, matching the expected output.
- k = 6: x = 2 * 3 = 6, cost 1. Output 1.
These match the expected output -1, 1, 1, 1, 2, 2, 1.

Sample 2: N = 4 = 2^2, M = 8, v = 2, a single prime, so only powers of 2 matter. Expected output for k = 0..7 is 2, 1, 1, -1, 1, -1, -1, -1.
- k = 1: x = 1, cost 1. Output 1.
- k = 2: x = 2 = 2^1, cost ceil(1/2) = 1. Output 1.
- k = 4: x = 4 = 2^2, cost ceil(2/2) = 1. Output 1.
- k = 0: the smallest power of 2 that is ≡ 0 mod 8 is 2^3, cost ceil(3/2) = 2. Output 2.
- k = 3, 5, 6, 7: no power of 2 (and no x = 2^e) gives an odd residue other than 1, and 6 = 2 * 3 needs the prime 3, which does not divide N. Output -1.
This confirms the single-prime formula, which the coder should implement and check first.

## 6. Tricky cases
- N = 1: only x = 1 divides, so k = 1 gives 1 and every other k gives -1. Also M = 1: the single line is k = 0, residue 0, and x = 1 ≡ 0 (mod 1), so the answer is 1.
- k = 0 and residues sharing a factor with M (for example gcd(k, M) > 1) need the non-unit part of the monoid.
- Large t (for a single prime with v = 1 and a long order mod M) can be on the order of M, so do not bound loops by small constants.
- Output must have exactly M lines, in order k = 0..M-1.
