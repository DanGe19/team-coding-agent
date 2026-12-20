# ABC473_E plan (status: COMPLETE)

## 1. Task
Given A[1..N] (0 <= A_i < K, N <= 2e5, K <= 1e9). Split A into contiguous blocks. A block is "good" if its sum is divisible by K. Maximise the number of good blocks. Output that maximum.

## 2. Key observation
Let P_0 = 0 and P_i = A_1 + ... + A_i (exact integers). A block (l, r] has sum P_r - P_l. It is divisible by K iff P_r mod K == P_l mod K. Let R_i = P_i mod K.

## 3. DP
- dp[r] = best score for prefix of length r. dp[0] = 0.
- dp[r] = max( max_{l<r} dp[l] , 1 + max_{l<r, R_l = R_r} dp[l] ).
- dp is non-decreasing in r (take l = r-1 with a zero-score block). So max_{l<r} dp[l] = dp[r-1], and the same-residue max equals dp at the latest such l.
- Recurrence: dp[r] = max( dp[r-1], 1 + best[R_r] ), where best is a dict from residue to dp[l] for the most recent l with R_l = that residue (or no entry).
- Update order: for each r from 1 to N, compute dp[r] first, then set best[R_r] = dp[r]. Initialise best[R_0 = 0] = dp[0] = 0.
- Complexity: O(N) time, O(N) memory (dict). Python: one pass, dict operations only.

## 4. Python notes
Read with sys.stdin.buffer. Keep prefix mod K as a running value to avoid big ints (the sum can be 2e14, Python handles it fine, but mod is cheaper).

## 5. Sample 1 walk-through (N=6, K=10, A = 6 8 2 2 6 4)
R: R0=0, R1=6, R2=4, R3=6, R4=8, R5=4, R6=8.
- best{0:0}, dp0=0.
- r=1: R=6, no entry; dp1 = dp0 = 0; best[6]=0.
- r=2: R=4, no entry; dp2 = 0; best[4]=0.
- r=3: R=6, best[6]=0, so 1 + 0 = 1; dp3 = max(0,1) = 1; best[6]=1.
- r=4: R=8, no entry; dp4 = 1; best[8]=1.
- r=5: R=4, best[4]=0, so 1; dp5 = max(1,1) = 1; best[4]=1.
- r=6: R=8, best[8]=1, so 2; dp6 = max(1,2) = 2.
Output 2. Matches the expected output.

## 6. Tricky cases
- K = 1: all residues are 0, so the answer is N (sample 2 gives 8).
- Zero values in A: consecutive equal prefix residues are fine.
- N = 1: answer is 1 if A_1 mod K == 0, else 0.
- Sums up to 2e5 * 1e9 = 2e14: fits in Python int, no overflow.
- Output a single integer per test.
