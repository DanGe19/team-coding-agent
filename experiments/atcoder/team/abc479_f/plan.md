# ABC479_F Narrow Passage — plan (status: PARTIAL)

## 1. Restatement
N distinct people at distinct coordinates S_i (0..1e9). Operation: pick a person at x, move them to x-1 or x+1; if someone is at the destination they are simultaneously moved to x (a swap of two neighbouring occupants, cost 1). Minimum number of operations to reach positions T_i (distinct), N <= 2e5.

## 2. What is established
- Each operation is either (a) move one person onto an empty adjacent cell (displacement 1), or (b) swap two persons standing on adjacent cells (both displace by 1; total |displacement| = 2).
- Lower bound from displacement: any operation changes sum_i |pos_i - T_i| by at most 2 (and by at most 1 for type (a)). Not tight by itself.
- Sample 1 check of the naive guess: S=(4,2,5), T=(3,4,1) with the identity assignment has sum |S_i - T_i| = 1+2+4 = 7, but the answer is 6, so the answer is NOT the plain identity-assignment displacement sum. Some swaps save cost by moving two persons toward their targets at once.
- Sample 2: S=(2,4,5,9), T=(2,4,5,1), answer 11; identity displacement sum = 0+0+0+8 = 8 < 11. So the answer can also exceed the identity displacement. Hence the answer is not a simple min over displacement sums either. Both facts indicate the answer depends on the relative order of persons (swaps reorder persons), which is the key missing piece.

## 3. What is missing
- A formula or reduction for the minimum number of operations. Candidate direction to test (not verified): model the process as sorting/routing labeled tokens on a line where an adjacent swap costs 1 and an empty move costs 1; the answer may be a min over permutations sigma of a cost that depends on inversions between the S-order and the T-order plus displacement, e.g. cost = sum |S_i - T_sigma(i)| counted with a correction for crossings. Not derived.
- Suggested verification plan for the tester: brute-force BFS over configurations for N <= 4 with small coordinates (positions in a bounded window) to tabulate answers; then test candidate formulas against the table and against the three samples (6, 11, 13).

## 4. Algorithm
Not determined. Do not implement until the formula is found; if a formula is found, expected complexity O(N log N) (sorting + Fenwick tree for inversion-type counts).

## 5. Tricky cases (to check once a formula exists)
- N = 1: answer |T_1 - S_1|.
- Coordinates up to 1e9 with N up to 2e5: answer can exceed 2^31 — use Python ints.
- Targets that coincide with current positions of other persons (forcing swaps).
- Sample 3 answer 13 is a good final check.
