# ABC484_G: Wildcard Construction (plan, status: PARTIAL)

## 1. Task
Strings S (length n <= 2000), X and Y (lengths 1..8), over {0, 1, ?}. A string T is built from a sequence t of blocks x and y with no two consecutive y, replacing x by X and y by Y; then each ? in T may become 0 or 1. Count binary strings Z of length n that agree with S (where S has a fixed bit, Z must equal it; where S has ?, Z is free) and that are good, i.e. that can be obtained this way. Output mod 998244353. Time limit 2 s.

## 2. Established reformulation
R1. Z is good iff there exists a valid block sequence t such that Z matches T(t) at every position where T(t) has a fixed bit. Here "matches" means the bit of Z equals the fixed bit of T(t), and ? in T(t) accepts both bits. So membership is: Z is in the language L = {Z : Z matches some T(t)}.
R2. The language L is regular. Build an NFA over binary input with these states:
- F: at a block boundary, last block was x or it is the start;
- A: at a block boundary, last block was y;
- (X, k) for 1 <= k < |X|: k characters of X consumed;
- (Y, k) for 1 <= k < |Y|: k characters of Y consumed.
Transitions on bit c (allowed by the pattern character at each position, so that a ? in X or Y accepts both bits):
- from F or A: consume X[0] to reach (X, 1) or F if |X| = 1;
- from F only: consume Y[0] to reach (Y, 1) or A if |Y| = 1. From A, Y cannot start (no YY).
- (X, k): consume X[k]; if k+1 = |X|, go to F.
- (Y, k): consume Y[k]; if k+1 = |Y|, go to A.
Accepting: F or A at the end (after reading the full Z).
R3. Counting: S restricts each position to one bit (fixed) or both bits (?). Count the distinct binary Z of length n that are accepted and compatible with S. Since the NFA may have several paths for the same Z, use subset construction (determinise): the DFA state is the set of NFA states reached so far.

## 3. Algorithm (proposed)
1. Encode NFA states as bits; at most 2 + (|X| - 1) + (|Y| - 1) <= 16 states, so a subset fits in a 16-bit mask.
2. dp = dict {mask_of_{F}: 1}. For each position p = 1..n: for each allowed bit c at position p (from S_p), compute the successor mask for every mask in dp. Accumulate counts mod 998244353.
3. After n positions, answer = sum of counts over masks containing F or A.
Complexity: O(n * D * 2 * 16) where D is the number of distinct masks that actually occur.

## 4. Missing piece (why PARTIAL)
The DP is correct, but its speed depends on D, the number of reachable subset states. In the worst case D could approach 2^16 and the loop would be about 2000 * 65536 * 2 * 16 steps, which is far too slow. I have not proved a bound on D. Plausible reasoning (unverified): the alive partial states are determined by the last at most 8 bits of Z plus which boundary states were reachable, so D should be modest, but this needs to be checked by running the subset DP on random and adversarial inputs (for example X = Y = all ?, and long X, Y of length 8 with ? in various places).
Coder should:
(a) implement the subset DP with bitmask transitions precomputed per (mask, bit) lazily in a dict cache;
(b) measure D on the three samples and on random inputs of length 2000 with |X| = |Y| = 8;
(c) if D is large, look for a canonical form, for example a DFA over the last 8 bits with a small flag set, and verify it against the subset DP.

## 5. Sample checks
Sample 1: S = ?0??11?1?, X = 0?1, Y = ?1?, expected 5. The statement lists the good strings 001111011, 001011010, 001011011, 001011110, 001011111. Check that the subset DP gives exactly these five.
Sample 2: S = 0?10?1?01?, X = ???, Y = ?????, expected 0. The statement's note is that y cannot appear twice in a row. I have not worked out by hand why no Z survives; the coder should confirm that the subset DP returns 0 and, if it does not, treat that as a bug in the automaton.
Sample 3: n = 60+, expected 992356689 mod p; use it as a large-scale check.

## 6. Tricky cases
- Blocks of length 1 (completion is immediate from the boundary state).
- Y can appear only separated by X blocks; "yy" is forbidden, but "yx y" is allowed.
- A boundary state reached by completing Y (state A) cannot start Y but can start X.
- Since |S| >= 1, the empty block sequence can never match; acceptance at the end must come from a completed block (the state F or A reached after the last bit), not from the initial state.
- Modular counts: keep everything mod 998244353.
- The count is over Z, not over sequences t: distinct t can give the same Z, so counting t would overcount. The subset DP avoids this.
