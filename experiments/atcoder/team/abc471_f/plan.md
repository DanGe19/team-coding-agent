# ABC471_F - Concat (maximize): plan

Status: PARTIAL. The reductions in sections 2a-2d are verified. The final step, choosing which K strings to use when several choices tie on length, is not worked out. See section 6.

## (1) Restatement
- N digit strings S_i, each of length 1..10. Choose exactly K of them, concatenate in any order, read as a decimal integer (leading zeros ignored). Maximise the value. Output it with no leading zeros ("0" if the value is 0).
- N, K <= 1e5.

## (2) Observations
- 2a. Fixed set T: the best order is the standard comparator order: sort by a+b > b+a (string concatenation compare). Exchange argument: for two adjacent strings a, b, the order ab vs ba gives the same total length, so comparing them lexicographically equals comparing numerically. This holds for any fixed set.
- 2b. In that order, any string whose first digit is nonzero comes before any string starting with 0 (if a starts with 0 and b starts with nonzero, then b+a > a+b). So if T contains a nonzero-leading string, the concatenation starts with a nonzero digit, nothing is stripped, and the number of digits equals Lambda(T) = sum of lengths.
- 2c. If T has only zero-leading strings, the value has Lambda(T) minus (leading zeros) digits, which can be fewer. Example: K=1, strings "0123" and "5": "0123" has value 123 (3 digits), "5" has value 5 (1 digit), so the zero-leading set wins even though Lambda is 4 vs 1. So digit count is NOT simply Lambda.
- 2d. Within one length class l, if two strings have equal length, replacing a chosen string by a lexicographically larger string of the same length increases the concatenation (same total length, larger at the first differing digit). So for any count vector (c_1, ..., c_10), the best choice takes, for each length l, the c_l lexicographically largest strings of length l.
- So the search space is count vectors (c_1..c_10) with sum c_l = K and c_l <= n_l (n_l = number of strings of length l).

## (3) Open part
- Need: among count vectors, which one gives the maximum concatenation. Two issues:
  (a) Among sets with a nonzero-leading string, the digit count is Lambda, so the maximum Lambda is preferred. The maximum-Lambda vectors are: take the longest strings. The boundary length l* gets the leftover count. But other count vectors can have the same Lambda (trading lengths), so ties need a lexicographic comparison that is not yet designed.
  (b) Zero-leading-only sets need a separate analysis (2c). Their value is determined by the sorted concatenation with its leading zeros stripped.
- Possible direction (unproven): compare the best Lambda among nonzero-leading sets with the best zero-leading set; then among the tied count vectors, compare the sorted concatenations. The number of tied count vectors may be large, so a DP or greedy over length classes is needed. This is where the plan is incomplete.

## (4) Walk-through of sample 1 (N=3, K=2, strings 123, 45, 6; expected 45123)
- Lambda for the 2-subsets: {123,45} = 5, {123,6} = 4, {45,6} = 3. All contain a nonzero-leading string.
- Max Lambda = 5 with {123, 45} (unique count vector: one of length 3, one of length 2).
- Comparator: "45"+"123" = "45123" vs "123"+"45" = "12345": "45123" is larger.
- Answer 45123. Expected 45123. OK.

Sample 2 (N=5, K=3; strings 00000, 00, 1, 0000, 000; expected 1000000000):
- Only "1" is nonzero-leading. Best set includes "1" plus the longest zeros: {1, 00000, 0000}: concatenation "1" + 9 zeros = 1000000000 (10 digits). Lambda = 10. Other sets give fewer digits. Expected 1000000000. OK.

Sample 3 (N=9, K=9, all strings): all nine chosen, order by comparator; expected 9008... (a 49-digit string). Tester to verify.

## (5) Tricky cases
- Strings of all zeros: value 0; only the all-zero set gives 0.
- A string of length 10 that is zero-leading.
- The answer may have ~1e6 digits (K up to 1e5, length up to 10). Build it as a string; do not convert to int. Output without leading zeros, and "0" if the value is zero.
- Comparator sort must use a+b vs b+a, not plain string comparison.
- Use fast input.

## (6) What is missing
- The exact rule that chooses the count vector (section 3) when Lambda ties, and the handling of zero-leading-only sets.
- The tester should write a brute force for small N (enumerate subsets and orders) to test any candidate rule against random small cases.
