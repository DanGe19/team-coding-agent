# ABC483_E: Typo Pairs (plan, status: COMPLETE)

## 1. Task
N strings (2 <= N <= 2e5) of length M (2 <= M <= 6), lowercase letters. Count pairs i < j whose Hamming distance is at most 2 (equal strings count). Time limit 4 s.

## 2. Observations
L1. Let c_d be the number of pairs with Hamming distance exactly d (d = 0, 1, 2). The answer is c_0 + c_1 + c_2.
L2 (wildcard keys). For a set T of positions, define the key of string s as s with the positions in T replaced by a wildcard. Two strings agree outside T iff they have the same key for T. Pair with difference set D (|D| = d) shares the key for T iff D is a subset of T.
- Size-0 keys (T = empty): a pair matches iff d = 0. So X0 = c_0, where X0 = sum over groups of equal full strings of C(group, 2).
- Size-1 keys (M of them): a d=0 pair matches all M; a d=1 pair matches exactly 1 (T = its position); d >= 2 matches none. So X1 = M*c_0 + c_1.
- Size-2 keys (C(M,2) of them): d=0 matches C(M,2); d=1 matches M-1 (the T that contain its position); d=2 matches 1 (T = D); so X2 = C(M,2)*c_0 + (M-1)*c_1 + c_2.
L3 (solve). c_0 = X0; c_1 = X1 - M*c_0; c_2 = X2 - C(M,2)*c_0 - (M-1)*c_1.

## 3. Algorithm
1. Read N, M and the strings.
2. For each subset T of positions with |T| in {0, 1, 2} (1 + M + C(M,2) <= 22 subsets), compute the key of every string and count groups. Sum C(g, 2) into X0, X1 or X2 by subset size.
3. Apply L3 and print c_0 + c_1 + c_2.
Vectorisation: store the strings as an N x M array of letter codes (0..25). For a subset T, key = base-27 encoding of the codes with the positions in T set to 26. Use numpy: np.unique(keys, return_counts=True), then sum c*(c-1)//2. Cost about 22 passes over N elements, well within 4 s. Without numpy, a dict per subset is about 4.4e6 dict operations, which is probably acceptable but risky.
Use Python int or int64 for the answer (at most C(2e5, 2) = 2e10).

## 4. Sample walk-through
Sample 1 (N = 3, M = 3; abc, abd, bac).
- X0: all strings distinct, X0 = 0, so c_0 = 0.
- X1: wildcard position 3 gives key "ab?" for abc and abd, one pair. Other single wildcards give no coincidences. X1 = 1, so c_1 = 1 - 3*0 = 1.
- X2: wildcard {1,2} gives "??c" for abc and "??c" for bac: one pair. Wildcard {1,3} gives "?b?" for abc and abd: one pair. Wildcard {2,3} gives "a??" for abc and abd: one pair. X2 = 3. c_2 = 3 - 0 - 2*1 = 1.
- Answer = 0 + 1 + 1 = 2. Matches the expected output 2 (pairs (1,2) and (1,3)).
Sample 2 (N = 9, M = 5, answer 31) is the check for repeated strings: the two "aaaaa" entries form c_0 = 1, which the formula handles through X0, X1, X2.

## 5. Tricky cases
- Repeated identical strings: they match every subset, which is why X0 must be computed separately and the subtraction L3 uses M and C(M,2).
- M = 2: C(M,2) = 1 and M - 1 = 1; the formulas still hold.
- Output a single integer.
