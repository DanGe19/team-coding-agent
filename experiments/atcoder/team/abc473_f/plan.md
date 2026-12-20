# ABC473_F plan (status: COMPLETE)

## 1. Task
String S (A/B), length N <= 5e5, Q <= 2e5 queries.
- "1 i c": set S_i = c.
- "2 l r": is substring T = S[l..r] obtainable from empty by inserting "A" anywhere or "AB" anywhere? Print Yes/No.

## 2. Key lemma
T is obtainable iff every prefix of T has #A >= #B (ballot condition), i.e. with +1 for A and -1 for B the running sum never goes negative.

Why (sketch):
- Necessity: every B comes from an inserted "AB" whose A is to its left in the final string. Scanning left to right, a B always has an unmatched A before it, so the running balance never goes below 0.
- Sufficiency: pair each B with the nearest unmatched A to its left (stack matching). Matched pairs nest properly. Every unmatched A can be inserted alone. The characters between a matched A and its B are either unmatched A's or nested complete pairs, so they can be built first and then the pair is inserted around them. Build order: insert the outer pairs and unmatched A's last, or simply insert them in the order that keeps each pair's stuff inside it.

## 3. Reduction for queries
Let d_i = +1 if S_i = A, -1 if S_i = B. T = S[l..r] is good iff, for the sub-array d[l..r], every prefix sum is >= 0, i.e. the minimum prefix sum of d[l..r] is >= 0.

## 4. Data structure
Non-lazy segment tree over d. Each node stores (sum, minprefix), where minprefix is the minimum over non-empty prefixes of its segment.
- Combine(left, right): sum = left.sum + right.sum; minprefix = min(left.minprefix, left.sum + right.minprefix).
- Point update: change d_i, recompute O(log N) ancestors.
- Query [l, r]: combine the O(log N) covering nodes in left-to-right order (keep an accumulator (sum, minprefix); start with an identity that has minprefix = +inf). Answer Yes iff minprefix >= 0.
- Complexity: O((N + Q) log N). Python: use an iterative bottom-up segment tree with two arrays (sum, minpref) of size 2*size. Left and right accumulators must be kept separately during the bottom-up query because the order of combination matters. Collect left nodes and right nodes, then combine.
- Use sys.stdin.buffer and join output lines.

## 5. Sample 1 walk-through
S = AABBAABABB, first query 2 1 10: d = +1 +1 -1 -1 +1 +1 -1 +1 -1 -1. Prefix sums: 1,2,1,0,1,2,1,2,1,0. Minimum is 0 >= 0, so Yes. Correct.
After "1 5 B": S = AABBBABABB. d prefix sums: 1,2,1,0,-1,... so minimum is -1, No. Correct.
"2 6 8": substring ABA, d = +1 -1 +1; prefix minimum 0 >= 0, Yes. Correct.
After "1 3 A": S = AAABBABABB, full prefix minimum 0, Yes. Correct.

## 6. Tricky cases
- l = r: single char. "B" is No, "A" is Yes.
- Queries that set the same character again (no change).
- The string may end with many A's (always fine) or start with B's (always No).
- Sample 2-like edge: N = 1.
