# ABC481_G Half-Baked — plan (status: PARTIAL)

## 1. Restatement
N <= 120000 pancakes. Pancake i is A_i or B_i (A_i < B_i < 998244353), each with probability 1/2 independently. Sort the chosen sizes ascending to get the stack; f(k) = expected size of the k-th from the top (k-th smallest). Output f(k) * 2^N mod 998244353 for k = 1..N. The statement guarantees f(k) * 2^N is an integer.

## 2. Established reduction (threshold decomposition)
Let the 2N candidate values be sorted w_1 < ... < w_{2N} (distinct except possibly equal A/B across pancakes; handle ties by grouping equal values, since the difference is 0 anyway).
For any outcome, kth_k = w_1 + sum_{j=1}^{2N-1} (w_{j+1} - w_j) * [kth_k > w_j] for the chosen values, where [kth_k > w_j] means the k-th smallest chosen value exceeds w_j.
Summing over all 2^N outcomes:
  answer_k = 2^N * w_1 + sum_j (w_{j+1} - w_j) * Cnt_j(k),
  Cnt_j(k) = number of outcomes with kth_k > w_j = number of outcomes with (#chosen values <= w_j) <= k-1.
For threshold w_j, classify pancakes: p_j = #pancakes with B_i <= w_j (both candidates low), q_j = #pancakes with A_i <= w_j < B_i (one low, one high), r_j = #pancakes with A_i > w_j (both high). Then
  Cnt_j(k) = 2^{p_j + r_j} * sum_{t=0}^{k-1-p_j} C(q_j, t)   (with the sum empty if k-1-p_j < 0).
Each step j -> j+1 changes exactly one pancake's classification (the pancake owning w_{j+1}), so (p,q,r) change by a single unit each step: total 2N updates. Prefix sums of binomial rows C(q, .) change by simple recurrences when q changes by 1 (S_{q+1}(m) = 2 S_q(m) - C(q, m)), and when p shifts the index shifts.

## 3. What is missing
- The summation step: answer_k for all k needs sum over j of weight_j * 2^{p_j+r_j} * S_{q_j}(k-1-p_j) for every k. Naively this is O(N * 2N) ~ 3e10 — too slow. The coder needs an efficient way to accumulate these "binomial prefix" contributions over all k (for example a divide-and-conquer or a generating-function / polynomial-style method, or a reformulation of the sum over outcomes by which pancake ends at rank k). Not yet designed.
- Alternative to consider: count per (pancake-rank) directly: the value at rank k equals a specific candidate in the sorted order; the probability that the k-th smallest equals a given candidate could be expressed via a sum of binomials per candidate, which may allow a sweep. Not verified.
- Arithmetic: all counts mod 998244353; binomials via factorials mod p (p prime > N, so fine). Need to handle w differences mod p.

## 4. Algorithm
Not finalized. Establish the decomposition above (it is correct by linearity), then find a fast accumulation (target O(N log^2 N) or O(N log N) with NTT if needed). Tester should first brute-force small N (2^N outcomes) to validate the decomposition on sample 1 (expected 14000, 36000, 62000) and sample 2 (48, 68, 92, 156, 260).

## 5. Tricky cases
- Equal candidate values across different pancakes (e.g. sample 2 has B_i = 2 for several pancakes? A_1=1,B_1=2 and A_2=2): grouping ties is needed so that differences are zero and classification is consistent.
- k = N and k = 1 boundaries; binomial index beyond q (C(q,t)=0 for t>q).
- N = 1: answer is (A_1 + B_1) * ... times: f(1) * 2 = A_1 + B_1.
- Values up to ~1e9: keep modular arithmetic; output must be f(k)*2^N mod p even when f(k) itself is a fraction.
