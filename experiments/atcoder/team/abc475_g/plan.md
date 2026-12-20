# ABC475_G plan (status: COMPLETE, with one step to confirm)

## 1. Task
T <= 10 test cases. Given N, D (2 <= D <= N <= 1e18). Among integers x in [1, N] not divisible by D, output one with the maximum number of divisors (any optimal one is accepted).

## 2. Key reduction
Let D = prod p^a_p (factorisation of D). x is NOT a multiple of D iff there exists a prime p | D with v_p(x) < a_p.
So the answer = max over primes p | D of F(p, a_p - 1), where F(p, c) = max d(x) over x <= N with v_p(x) <= c.

## 3. Structure of the optimum (exchange argument)
For fixed p and cap c, the optimum has the form x = p^e * y where 0 <= e <= c and y is composed of primes other than p, with non-increasing exponents when the primes are taken in increasing order (skipping p). Reason: swapping exponents between two non-p primes q < r with exponent(q) < exponent(r) keeps d(x) and lowers x. So we only need to search these "Hardy-Ramanujan-like" numbers.

## 4. Algorithm
1. Factor D. D <= 1e18: trial division up to about 1e6, then Miller-Rabin and Pollard's rho for the rest. Keep the list of (p, a_p).
2. For each prime p | D with cap c = a_p - 1:
   - DFS over the list of primes P' = first ~16-20 primes excluding p, in increasing order. At each prime, choose exponent e from 0 up to the previous exponent (non-increasing), with product <= N / (current product), and multiply by the chosen p^e for e in [0, c] (chosen once for p).
   - Track the best divisor count (product of (e+1)). Prune by N.
   - A simple, safe DFS: state (index, current value, divisor count, max exponent allowed). Include p's factor as an outer loop over e in [0, c] with p^e <= N, multiplying the value by p^e and the divisor count by (e+1), then run the DFS on the other primes with the value limit N / p^e.
3. Answer = max over all (p, e) of the DFS result. Output the number with the max count (we need the actual number, so track the argmax value).
4. If D's only prime p has a_p = 1 (D is squarefree prime or product), c = 0 for that prime, so p is excluded entirely.

## 5. Complexity
The number of Hardy-Ramanujan integers up to 1e18 is in the order of 1e5 range (estimate, to verify by running the DFS). With at most about 15 distinct primes in D and T <= 10, this is fine in Python if the DFS is iterative or the recursion depth is small (depth <= about 20).

## 6. Sample walk-through
- N=10, D=2: p=2, c=0. Odd numbers <= 10 with max divisors: 9 = 3^2 has 3 divisors. Output 9. Matches.
- N=17, D=4: D = 2^2, p=2, c=1. Numbers <= 17 with v_2 <= 1: 15 = 3*5 (4 divisors), 12 is excluded (v_2=2). Also 6, 10, 14 have 4 divisors. Max = 4 (e.g. 15). Expected output 15, and the statement accepts 6, 10, 14, so any of them is fine.
- N=2026, D=919 (prime): p=919, c=0. Max divisors <= 2026 not using 919: 1680 has 40 divisors. Expected 1680. The DFS should reach it.

## 7. Tricky cases
- D = N (only multiples of N excluded; N itself excluded). Pick a smaller number.
- D large prime (> N): then no multiple of D exists <= N, so the answer is the unconstrained max divisor count <= N. Handle: if p > N, any x works (cap irrelevant). The DFS with p excluded still gives the right answer, but p^0 = 1 is the only choice, and including p is harmless.
- D = 2 with N = 2: candidates 1 only, answer 1.
- Big N = 1e18: use Python big ints; watch the product overflow only in terms of N bound checks (none needed).
