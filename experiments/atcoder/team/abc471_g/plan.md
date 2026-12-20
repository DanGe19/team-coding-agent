# ABC471_G - Caeser Syllables: plan

Status: COMPLETE (formula checked on sample 1 by hand; samples 2 and 3 to be run by the tester). Main risk: speed and memory at N = 7e6 in Python. Use numpy.

## (1) Restatement
- K symbols with vowel flags V_0..V_{K-1}. A string's syllable count = number of maximal runs of vowels.
- A is generated from (seed, M, b_1..b_M) by the PRNG below. For each shift k = 0..K-1, A'_i = (A_i + k) mod K; output the syllable count of A' for each k.
- N up to 7e6, K up to 2300, M up to min(N, 1e5).

## (2) Generator details (easy to get wrong)
- A_i = b_i for i <= M. The state advances ONLY in the else branch, so the state used for i > M is state_{j} with j = i - M - 1, starting from state_0 = seed.
- Recurrence: state_{j+1} = a * state_j + c (mod 2^64), a = 6364136223846793005, c = 2026081520260815.
- Vectorised jump-ahead: P_j = a^j (mod 2^64), G_j = sum_{t<j} a^t (mod 2^64), state_j = seed * P_j + c * G_j (mod 2^64). With numpy uint64, cumprod and cumsum wrap mod 2^64. Compute for j = 0..(N-M-1).
- x = (((state >> 18) XOR state) >> 27) mod 2^32. r = state >> 59 (values 0..31). y = ((x >> r) + (x << (32 - r))) mod 2^32. A_i = y mod K.
- Use only np.uint64 constants everywhere; mixing with Python ints can silently become float64 in numpy.

## (3) Syllable formula
- With a sentinel V_0 = 0: syllables(A') = sum_i V_i - sum_{i>=2} V_i V_{i-1}, where V_i = V[A'_i].
- For shift k: V_i = V[(A_i + k) mod K].
- Term 1: T1(k) = sum_x h[x] * V[(x + k) mod K], where h = histogram of A. Compute as a K x K matrix times vector: K^2 = 5.3e6 operations.
- Term 2: Q(k) = sum_{x,y} cnt[x][y] * V[(x+k) mod K] * V[(y+k) mod K], where cnt[x][y] = #{i >= 2 : A_i = x, A_{i-1} = y}. Build cnt with bincount of key A_i * K + A_{i-1}, minlength K^2.
- Answer(k) = T1(k) - Q(k).

## (4) Fast evaluation of Q for all k
- Substitute y = x - d (mod K). Then Q(k) = sum_d sum_x a_d[x] * b_d[(x + k) mod K], where a_d[x] = cnt[x][(x - d) mod K] and b_d[u] = V[u] * V[(u - d) mod K].
- Each inner sum is a circular cross-correlation of length K. Let c_d(k) = sum_x a_d[x] b_d[x+k]. Its FFT is conj(FFT(a_d)) * FFT(b_d).
- So Q = inverse FFT of (sum over d of conj(FFT(a_d)) * FFT(b_d)), real part, length K. Do all d at once with rfft along axis 1 on K x K matrices.
- Round the result to the nearest integer. Values are at most N (about 7e6), so float64 error is small.
- Complexity: O(K^2 log K) with numpy, plus O(N) for generation and histograms.

## (5) Walk-through of sample 1 (N=4, K=6, A = (4,2,4,1), V = [1,1,0,0,1,0])
- k=0: A' = (4,2,4,1), V' = (1,0,1,1). Sum V = 3. Pairs i>=2: (V_2,V_1)=(0,1)->0, (V_3,V_2)=(1,0)->0, (V_4,V_3)=(1,1)->1. Syllables = 3 - 1 = 2. Expected 2.
- k=1: A' = (5,3,5,2), V' = (0,0,0,0). Result 0. Expected 0.
- k=2: A' = (0,4,0,3), so V' = (V[0], V[4], V[0], V[3]) = (1,1,1,0). Sum = 3. Pairs i>=2: (V_2,V_1)=1, (V_3,V_2)=1, (V_4,V_3)=0, total 2. Syllables = 3 - 2 = 1. Expected 1.
- The other k values follow from the same formula; the tester should check all six.

## (6) Tricky cases
- K = 1: every A_i is 0 and the only shift is k = 0; the answer is 1 if V_0 = 1 (the whole string is one syllable), else 0. The formula gives the same result.
- All A equal to one vowel: syllables = 1 for every shift with that vowel.
- N = 1: no pairs.
- M = N: no PRNG values needed; do not run jump-ahead with negative length.
- Ensure seed (up to 2^60 - 1) fits uint64.
- Memory: about 7 arrays of 7e6 uint64 (~56 MB each). Delete intermediates; stay under 1024 MiB.
- Output K lines, each an integer.
