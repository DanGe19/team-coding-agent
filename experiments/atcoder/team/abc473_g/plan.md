# ABC473_G plan (status: PARTIAL)

## 1. Task
N cards, a uniformly random permutation of 1..N, face down. Process: x starts at 1. Repeatedly flip one card. If it shows x, eat it and x += 1. Otherwise flip it back and remember its value. Stop when x > N. We act to minimise the expected number of operations. Output P(total operations = K) mod 998244353, for N <= 5e5, N <= K <= 1e9.

## 2. What is known
- Sample 1 (N=3, K=4) gives 1/2. Sample 2 (N=3, K=6) gives 0. Sample 3 (N=5e5, K=777777) gives 251612105.
- Operations are at least N (each card must be flipped at least once to be eaten).
- Once every value is known, the remaining cards can be eaten in order with no waste.
- The distribution of the total depends on the optimal policy, which I have not determined.

## 3. What is missing
- The optimal policy. I did not establish whether it is greedy (always flip a new card when x is not yet known, and eat when it matches). The sample explanation suggests the policy compares states of "which values are remembered". Needed: a proof or a characterisation of the states, and a count of paths with total length K.
- A closed form or recurrence for the probability of total length K (likely a combinatorial count over permutations with a given number of "wasted" flips, weighted by 1/N!, reduced to O(N) or O(N log N) with factorials). Not yet derived.
- Verification against sample 1: the sample shows probabilities 1/6 (length 3), 1/2 (length 4) and 1/3 (length 5). Any candidate policy must reproduce these exactly.

## 4. Suggested next step for the coder once the policy is known
Precompute factorials and inverse factorials mod 998244353 up to N. Evaluate the count for K by a formula in O(N). Treat K < N and K > 2N-1 carefully; from the sample, lengths range roughly from N to 2N-1 (where the max waste is achieved). Check K > max length gives 0 (sample 2: N=3, K=6 gives 0).

## 5. Tricky cases (for later)
- N = 1: the only answer is K = 1 with probability 1, so the output is 1 for K = 1 and 0 otherwise. Check against the rule once found.
- K outside the reachable range: output 0.
- Modular inverses of N! and of other denominators: fine, since N < p.
